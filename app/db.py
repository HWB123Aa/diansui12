import base64
import binascii
import hashlib
import hmac
import json
import os
import secrets
import shutil
import sqlite3
from datetime import date, datetime

from . import applog, config

_conn = None
_active_profile_id = None
_unlocked_profiles = set()
log = applog.get_logger("db")

_PASSWORD_ALGO = "pbkdf2_sha256"
_PASSWORD_ITERATIONS = 240000

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL UNIQUE,
    created_at    TEXT,
    last_used_at  TEXT,
    password_hash TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS subject (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE,
    sort    INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS chapter (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id  INTEGER NOT NULL,
    name        TEXT NOT NULL,
    sort        INTEGER DEFAULT 0,
    UNIQUE(subject_id, name),
    FOREIGN KEY(subject_id) REFERENCES subject(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS question (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id  INTEGER NOT NULL,
    chapter_id  INTEGER,
    qtype       TEXT NOT NULL,
    stem        TEXT NOT NULL,
    options     TEXT DEFAULT '[]',
    answer      TEXT NOT NULL,
    analysis    TEXT DEFAULT '',
    tags        TEXT DEFAULT '',
    created_at  TEXT,
    updated_at  TEXT
);

CREATE TABLE IF NOT EXISTS answer_record (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id  INTEGER NOT NULL DEFAULT 1,
    question_id INTEGER NOT NULL,
    answered_at TEXT NOT NULL,
    user_answer TEXT,
    is_correct  INTEGER NOT NULL,
    cost_ms     INTEGER DEFAULT 0,
    reason      TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS review_state (
    profile_id   INTEGER NOT NULL DEFAULT 1,
    question_id  INTEGER NOT NULL,
    next_date    TEXT NOT NULL,
    interval_days INTEGER DEFAULT 0,
    ease          REAL DEFAULT 2.5,
    streak        INTEGER DEFAULT 0,
    lapses        INTEGER DEFAULT 0,
    reviews       INTEGER DEFAULT 0,
    last_review   TEXT,
    last_quality  INTEGER,
    PRIMARY KEY(profile_id, question_id)
);

CREATE INDEX IF NOT EXISTS idx_question_subject ON question(subject_id);
CREATE INDEX IF NOT EXISTS idx_question_chapter ON question(chapter_id);
CREATE INDEX IF NOT EXISTS idx_question_type ON question(qtype);
CREATE INDEX IF NOT EXISTS idx_record_question ON answer_record(question_id);
CREATE INDEX IF NOT EXISTS idx_record_time ON answer_record(answered_at);
CREATE INDEX IF NOT EXISTS idx_state_next ON review_state(next_date);
"""

def today_str():
    return date.today().isoformat()

def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def _validate_password(password):
    if password is None or password == "":
        raise ValueError("密码不能为空")
    if len(password) < 4:
        raise ValueError("密码至少 4 位")
    if len(password) > 64:
        raise ValueError("密码最多 64 位")

def _encode_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _PASSWORD_ITERATIONS)
    return "{}${}${}${}".format(
        _PASSWORD_ALGO,
        _PASSWORD_ITERATIONS,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )

def _password_matches(password, encoded):
    if not encoded or password is None:
        return False
    try:
        algo, iterations, salt_text, digest_text = encoded.split("$", 3)
        if algo != _PASSWORD_ALGO:
            return False
        iterations = int(iterations)
        if iterations < 10000 or iterations > 2000000:
            return False
        salt = base64.b64decode(salt_text.encode("ascii"), validate=True)
        expected = base64.b64decode(digest_text.encode("ascii"), validate=True)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, iterations)
    except (ValueError, TypeError, binascii.Error, UnicodeError):
        return False
    return hmac.compare_digest(actual, expected)

def _profile_secret(profile_id):
    row = get_conn().execute(
        "SELECT id, name, password_hash FROM profile WHERE id = ?",
        (profile_id,)).fetchone()
    return dict(row) if row else None

def verify_profile_password(profile_id, password):
    row = _profile_secret(profile_id)
    if not row:
        return False
    if not row["password_hash"]:
        return True
    return _password_matches(password, row["password_hash"])

def unlock_profile(profile_id, password):
    row = _profile_secret(profile_id)
    if not row:
        return False
    if not row["password_hash"] or _password_matches(password, row["password_hash"]):
        _unlocked_profiles.add(profile_id)
        return True
    return False

def lock_profile(profile_id):
    _unlocked_profiles.discard(profile_id)

def _require_password(profile_id, password):
    row = _profile_secret(profile_id)
    if not row:
        raise ValueError("这个学习档案不存在")
    if not row["password_hash"]:
        return True
    if password is None:
        raise PermissionError("这个学习档案已加锁，需要输入密码")
    if not _password_matches(password, row["password_hash"]):
        raise PermissionError("密码不正确")
    return True

def _public_profile(row):
    data = dict(row)
    data["locked"] = bool(data.pop("password_hash", ""))
    return data

def _has_column(conn, table, column):
    return column in {row["name"] for row in conn.execute(
        "PRAGMA table_info({})".format(table)).fetchall()}

def _ensure_default_profile(conn):
    row = conn.execute("SELECT id FROM profile WHERE id = 1").fetchone()
    if row:
        return 1
    try:
        conn.execute(
            "INSERT INTO profile(id, name, created_at, last_used_at) "
            "VALUES(1, ?, ?, ?)",
            ("我的学习档案", now_str(), now_str()),
        )
        return 1
    except sqlite3.IntegrityError:
        row = conn.execute("SELECT id FROM profile ORDER BY id LIMIT 1").fetchone()
        return row["id"] if row else 1

def _migrate_schema(conn):
    profile_id = _ensure_default_profile(conn)

    if not _has_column(conn, "profile", "password_hash"):
        conn.execute(
            "ALTER TABLE profile ADD COLUMN password_hash TEXT DEFAULT ''")

    if not _has_column(conn, "answer_record", "profile_id"):
        conn.execute(
            "ALTER TABLE answer_record ADD COLUMN profile_id INTEGER NOT NULL DEFAULT {}".format(
                int(profile_id)))
        conn.execute("UPDATE answer_record SET profile_id = ?", (profile_id,))

    if not _has_column(conn, "review_state", "profile_id"):
        conn.execute("ALTER TABLE review_state RENAME TO review_state_legacy")
        conn.execute(
            "CREATE TABLE review_state ("
            " profile_id INTEGER NOT NULL DEFAULT 1,"
            " question_id INTEGER NOT NULL,"
            " next_date TEXT NOT NULL,"
            " interval_days INTEGER DEFAULT 0,"
            " ease REAL DEFAULT 2.5,"
            " streak INTEGER DEFAULT 0,"
            " lapses INTEGER DEFAULT 0,"
            " reviews INTEGER DEFAULT 0,"
            " last_review TEXT,"
            " PRIMARY KEY(profile_id, question_id))")
        conn.execute(
            "INSERT INTO review_state(profile_id, question_id, next_date, "
            "interval_days, ease, streak, lapses, reviews, last_review) "
            "SELECT ?, question_id, next_date, interval_days, ease, streak, "
            "lapses, reviews, last_review FROM review_state_legacy",
            (profile_id,))
        conn.execute("DROP TABLE review_state_legacy")

    if not _has_column(conn, "review_state", "last_quality"):
        conn.execute("ALTER TABLE review_state ADD COLUMN last_quality INTEGER")

    conn.execute("CREATE INDEX IF NOT EXISTS idx_record_profile "
                 "ON answer_record(profile_id, question_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_state_profile_next "
                 "ON review_state(profile_id, next_date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_question_type "
                 "ON question(qtype)")

def _resolve_profile_id(conn):
    preferred = config.get_user("active_profile", "")
    if preferred:
        row = conn.execute("SELECT id FROM profile WHERE id = ?",
                           (preferred,)).fetchone()
        if row:
            return row["id"]
    row = conn.execute("SELECT id FROM profile ORDER BY id LIMIT 1").fetchone()
    return row["id"] if row else None

def active_profile_id():
    global _active_profile_id
    if _active_profile_id is None:
        _active_profile_id = _resolve_profile_id(get_conn())
    return _active_profile_id

def list_profiles():
    conn = get_conn()
    rows = conn.execute(
        "SELECT p.id, p.name, p.created_at, p.last_used_at, "
        " CASE WHEN IFNULL(p.password_hash, '') <> '' THEN 1 ELSE 0 END AS locked, "
        " (SELECT COUNT(*) FROM answer_record r WHERE r.profile_id = p.id) AS answered, "
        " (SELECT MAX(answered_at) FROM answer_record r WHERE r.profile_id = p.id) "
        "   AS last_answer "
        "FROM profile p ORDER BY p.last_used_at DESC, p.id"
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["locked"] = bool(item.get("locked"))
        result.append(item)
    return result

def get_profile(profile_id):
    row = get_conn().execute(
        "SELECT id, name, created_at, last_used_at, password_hash "
        "FROM profile WHERE id = ?",
        (profile_id,)).fetchone()
    return _public_profile(row) if row else None

def active_profile():
    pid = active_profile_id()
    return get_profile(pid) if pid else None

def set_active_profile(profile_id, password=None):
    global _active_profile_id
    conn = get_conn()
    row = _profile_secret(profile_id)
    if not row:
        raise ValueError("这个学习档案不存在")
    if row["password_hash"] and profile_id not in _unlocked_profiles:
        if not password:
            raise PermissionError("这个学习档案已加锁，需要输入密码")
        if not _password_matches(password, row["password_hash"]):
            raise PermissionError("密码不正确")
        _unlocked_profiles.add(profile_id)
    if _active_profile_id and _active_profile_id != profile_id:
        _unlocked_profiles.discard(_active_profile_id)
    _active_profile_id = profile_id
    conn.execute("UPDATE profile SET last_used_at = ? WHERE id = ?",
                 (now_str(), profile_id))
    conn.commit()
    config.set_user("active_profile", profile_id)
    log.info("切换档案 id=%s", profile_id)
    return get_profile(profile_id)

def _seed_profile_states(conn, profile_id):
    conn.execute(
        "INSERT OR IGNORE INTO review_state(profile_id, question_id, next_date) "
        "SELECT ?, id, ? FROM question",
        (profile_id, today_str()))

def create_profile(name, password=""):
    name = (name or "").strip()
    if not name:
        raise ValueError("档案名称不能为空")
    if len(name) > 20:
        raise ValueError("档案名称最多 20 个字")
    if password:
        _validate_password(password)
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO profile(name, created_at, last_used_at, password_hash) "
            "VALUES(?, ?, ?, ?)",
            (name, now_str(), now_str(), _encode_password(password) if password else ""))
        profile_id = cur.lastrowid
        _seed_profile_states(conn, profile_id)
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        raise ValueError("已经有同名档案了")
    _unlocked_profiles.add(profile_id)
    log.info("新建档案 id=%s", profile_id)
    return get_profile(profile_id)

def set_profile_password(profile_id, new_password, old_password=None):
    _validate_password(new_password)
    row = _profile_secret(profile_id)
    if not row:
        raise ValueError("这个学习档案不存在")
    if row["password_hash"] and not _password_matches(
            old_password, row["password_hash"]):
        raise PermissionError("当前密码不正确")
    conn = get_conn()
    conn.execute("UPDATE profile SET password_hash = ? WHERE id = ?",
                 (_encode_password(new_password), profile_id))
    conn.commit()
    _unlocked_profiles.add(profile_id)
    return get_profile(profile_id)

def clear_profile_password(profile_id, old_password=None):
    row = _profile_secret(profile_id)
    if not row:
        raise ValueError("这个学习档案不存在")
    if not row["password_hash"]:
        return get_profile(profile_id)
    if not _password_matches(old_password, row["password_hash"]):
        raise PermissionError("当前密码不正确")
    conn = get_conn()
    conn.execute("UPDATE profile SET password_hash = '' WHERE id = ?",
                 (profile_id,))
    conn.commit()
    _unlocked_profiles.add(profile_id)
    return get_profile(profile_id)

def rename_profile(profile_id, name, password=None):
    name = (name or "").strip()
    if not name:
        raise ValueError("档案名称不能为空")
    if len(name) > 20:
        raise ValueError("档案名称最多 20 个字")
    _require_password(profile_id, password)
    conn = get_conn()
    try:
        conn.execute("UPDATE profile SET name = ? WHERE id = ?", (name, profile_id))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        raise ValueError("已经有同名档案了")
    return get_profile(profile_id)

def delete_profile(profile_id, password=None):
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) AS c FROM profile").fetchone()["c"]
    if total <= 1:
        raise ValueError("至少要保留一个学习档案")
    if _active_profile_id == profile_id:
        raise ValueError("不能删除当前正在使用的档案，请先切换到其他档案")
    _require_password(profile_id, password)
    conn.execute("DELETE FROM answer_record WHERE profile_id = ?", (profile_id,))
    conn.execute("DELETE FROM review_state WHERE profile_id = ?", (profile_id,))
    conn.execute("DELETE FROM profile WHERE id = ?", (profile_id,))
    conn.commit()
    _unlocked_profiles.discard(profile_id)
    log.info("删除档案 id=%s", profile_id)
    return list_profiles()

def init_profiles():
    conn = get_conn()
    active_profile_id()
    for item in list_profiles():
        _seed_profile_states(conn, item["id"])
    conn.commit()

def get_conn():
    global _conn, _active_profile_id
    if _conn is None:
        config.ensure_dirs()
        _conn = sqlite3.connect(config.DB_PATH)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA foreign_keys = ON")
        _conn.executescript(SCHEMA)
        _migrate_schema(_conn)
        _conn.commit()
        _active_profile_id = _resolve_profile_id(_conn)
        log.info("打开数据库 %s", config.DB_PATH)
    return _conn

def close_conn():
    global _conn
    if _conn is not None:
        _conn.close()
        _conn = None
    _unlocked_profiles.clear()

def list_subjects():
    rows = get_conn().execute(
        "SELECT id, name FROM subject ORDER BY sort, id"
    ).fetchall()
    return [dict(r) for r in rows]

def subject_id_of(name):

    if not name or name == "全部科目":
        return None
    row = get_conn().execute("SELECT id FROM subject WHERE name = ?", (name,)).fetchone()
    return row["id"] if row else None

def add_subject(name):
    name = (name or "").strip()
    if not name:
        raise ValueError("科目名称不能为空")
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO subject(name, sort) "
            "VALUES(?, (SELECT IFNULL(MAX(sort), 0) + 1 FROM subject))",
            (name,),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        conn.rollback()
        raise ValueError("这个科目已经存在了")

def delete_subject(subject_id):
    conn = get_conn()
    qids = [r["id"] for r in conn.execute(
        "SELECT id FROM question WHERE subject_id = ?", (subject_id,)
    ).fetchall()]
    for qid in qids:
        _purge_question(conn, qid)
    conn.execute("DELETE FROM chapter WHERE subject_id = ?", (subject_id,))
    conn.execute("DELETE FROM subject WHERE id = ?", (subject_id,))
    conn.commit()
    log.info("删除科目 id=%s，连带 %s 道题", subject_id, len(qids))

def list_chapters(subject_id=None):
    conn = get_conn()
    if subject_id is None:
        rows = conn.execute(
            "SELECT id, subject_id, name FROM chapter ORDER BY subject_id, sort, id"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, subject_id, name FROM chapter WHERE subject_id = ? "
            "ORDER BY sort, id",
            (subject_id,),
        ).fetchall()
    return [dict(r) for r in rows]

def add_chapter(subject_id, name):
    name = (name or "").strip()
    if not name:
        raise ValueError("章节名称不能为空")
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO chapter(subject_id, name, sort) VALUES(?, ?, "
            "(SELECT IFNULL(MAX(sort), 0) + 1 FROM chapter WHERE subject_id = ?))",
            (subject_id, name, subject_id),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        conn.rollback()
        raise ValueError("这个科目下已经有同名章节")

def _row_to_question(row):
    q = dict(row)
    raw = q.get("options") or "[]"
    try:
        q["options"] = json.loads(raw)
    except (ValueError, TypeError):
        q["options"] = []
    if not isinstance(q["options"], list):
        q["options"] = []
    return q

def get_question(qid):
    row = get_conn().execute(
        "SELECT q.*, s.name AS subject_name, c.name AS chapter_name "
        "FROM question q "
        "LEFT JOIN subject s ON s.id = q.subject_id "
        "LEFT JOIN chapter c ON c.id = q.chapter_id "
        "WHERE q.id = ?",
        (qid,),
    ).fetchone()
    return _row_to_question(row) if row else None

def _like(keyword):

    escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return "%{}%".format(escaped)

LIKE_CLAUSE = ("AND (q.stem LIKE ? ESCAPE '\\' OR q.tags LIKE ? ESCAPE '\\' "
               "OR q.analysis LIKE ? ESCAPE '\\')")

def list_questions(subject_id=None, chapter_id=None, qtype=None,
                   keyword=None, limit=None, offset=0, with_stats=True):
    pid = active_profile_id()
    sql = [
        "SELECT q.*, s.name AS subject_name, c.name AS chapter_name,",
        "  rs.interval_days, rs.streak, rs.next_date",
    ]
    args = []
    if with_stats:
        sql.append(
            ", (SELECT COUNT(*) FROM answer_record r WHERE r.question_id = q.id"
            "   AND r.profile_id = ?) AS done_times")
        sql.append(
            ", (SELECT IFNULL(ROUND(AVG(r.is_correct) * 100), 0) FROM answer_record r"
            "   WHERE r.question_id = q.id AND r.profile_id = ?) AS accuracy")
        args.extend([pid, pid])
    sql.append("FROM question q"
               " LEFT JOIN subject s ON s.id = q.subject_id"
               " LEFT JOIN chapter c ON c.id = q.chapter_id"
               " LEFT JOIN review_state rs ON rs.question_id = q.id AND rs.profile_id = ?")
    args.append(pid)
    sql.append("WHERE 1 = 1")
    if subject_id:
        sql.append("AND q.subject_id = ?")
        args.append(subject_id)
    if chapter_id:
        sql.append("AND q.chapter_id = ?")
        args.append(chapter_id)
    if qtype:
        sql.append("AND q.qtype = ?")
        args.append(qtype)
    if keyword:
        sql.append(LIKE_CLAUSE)
        like = _like(keyword)
        args.extend([like, like, like])
    sql.append("ORDER BY q.id DESC")
    if limit:
        sql.append("LIMIT ? OFFSET ?")
        args.extend([int(limit), max(0, int(offset or 0))])
    rows = get_conn().execute(" ".join(sql), args).fetchall()
    return [_row_to_question(r) for r in rows]

def all_stems():
    rows = get_conn().execute("SELECT stem FROM question").fetchall()
    return {row["stem"] for row in rows}

def stems_of_subject(subject_id):
    rows = get_conn().execute(
        "SELECT stem FROM question WHERE subject_id = ?", (subject_id,)).fetchall()
    return {row["stem"] for row in rows}

def prepare_question(data):
    stem = (data.get("stem") or "").strip()
    if not stem:
        raise ValueError("题干不能为空")
    subject_id = data.get("subject_id")
    if not subject_id:
        raise ValueError("科目不能为空")
    qtype = data.get("qtype") or "single"
    if qtype not in config.QTYPE_ORDER:
        raise ValueError("题型不正确")
    answer = (data.get("answer") or "").strip()
    if not answer:
        raise ValueError("答案不能为空")
    options = [str(item).strip() for item in (data.get("options") or [])
               if str(item).strip()]

    if qtype in ("single", "multiple", "order"):
        if len(options) < 2:
            raise ValueError("选择题至少要有两个选项")
        letters = "".join(ch for ch in answer.upper() if "A" <= ch <= "Z")
        valid = [chr(ord("A") + i) for i in range(len(options))]
        if not letters or any(ch not in valid for ch in letters):
            raise ValueError("答案字母超出了选项范围")
        if qtype == "single":
            if len(letters) != 1:
                raise ValueError("单选题答案只能是一个字母")
            answer = letters
        elif qtype == "multiple":
            answer = "".join(sorted(set(letters)))
        else:
            if len(letters) != len(options) or set(letters) != set(valid):
                raise ValueError("排序题答案必须是所有选项字母各出现一次")
            answer = letters
    else:
        options = []
        if qtype == "judge":
            if answer in ("正确", "true", "True", "T", "√"):
                answer = "对"
            elif answer in ("错误", "false", "False", "F", "×"):
                answer = "错"
            if answer not in ("对", "错"):
                raise ValueError("判断题答案只能是对或错")

    return {
        "subject_id": subject_id,
        "chapter_id": data.get("chapter_id"),
        "qtype": qtype,
        "stem": stem,
        "options": options,
        "answer": answer,
        "analysis": (data.get("analysis") or "").strip(),
        "tags": (data.get("tags") or "").strip(),
    }

def add_question(data):
    return add_questions_bulk([data])[0]

def add_questions_bulk(items):
    prepared = [prepare_question(data) for data in items]
    conn = get_conn()
    qids = []
    try:
        for data in prepared:
            cur = conn.execute(
                "INSERT INTO question(subject_id, chapter_id, qtype, stem, options, "
                "answer, analysis, tags, created_at, updated_at) "
                "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    data["subject_id"],
                    data["chapter_id"],
                    data["qtype"],
                    data["stem"],
                    json.dumps(data["options"], ensure_ascii=False),
                    data["answer"],
                    data["analysis"],
                    data["tags"],
                    now_str(),
                    now_str(),
                ),
            )
            qids.append(cur.lastrowid)

        for qid in qids:
            conn.execute(
                "INSERT OR IGNORE INTO review_state(profile_id, question_id, next_date) "
                "SELECT id, ?, ? FROM profile",
                (qid, today_str()),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return qids

def update_question(qid, data):
    data = prepare_question(data)
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE question SET subject_id = ?, chapter_id = ?, qtype = ?, stem = ?, "
            "options = ?, answer = ?, analysis = ?, tags = ?, updated_at = ? "
            "WHERE id = ?",
            (
                data["subject_id"],
                data["chapter_id"],
                data["qtype"],
                data["stem"],
                json.dumps(data["options"], ensure_ascii=False),
                data["answer"],
                data["analysis"],
                data["tags"],
                now_str(),
                qid,
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

def _purge_question(conn, qid):
    conn.execute("DELETE FROM answer_record WHERE question_id = ?", (qid,))
    conn.execute("DELETE FROM review_state WHERE question_id = ?", (qid,))
    conn.execute("DELETE FROM question WHERE id = ?", (qid,))

def delete_question(qid):
    conn = get_conn()
    _purge_question(conn, qid)
    conn.commit()

def dedupe_questions():


    conn = get_conn()
    rows = conn.execute(
        "SELECT stem, GROUP_CONCAT(id) AS ids FROM question "
        "GROUP BY subject_id, stem HAVING COUNT(1) > 1"
    ).fetchall()
    removed = 0
    for row in rows:
        ids = sorted(int(x) for x in row["ids"].split(","))
        keep = ids[0]
        for dup in ids[1:]:
            conn.execute(
                "INSERT OR IGNORE INTO review_state"
                "(profile_id, question_id, next_date, interval_days, ease, streak, lapses, reviews, last_quality, last_review) "
                "SELECT profile_id, ?, next_date, interval_days, ease, streak, lapses, reviews, last_quality, last_review "
                "FROM review_state WHERE question_id = ?",
                (keep, dup),
            )
            conn.execute(
                "UPDATE answer_record SET question_id = ? WHERE question_id = ?",
                (keep, dup),
            )
            conn.execute("DELETE FROM review_state WHERE question_id = ?", (dup,))
            conn.execute("DELETE FROM question WHERE id = ?", (dup,))
            removed += 1
    conn.commit()
    return removed

def count_questions(subject_id=None, qtype=None, keyword=None):
    sql = ["SELECT COUNT(*) AS c FROM question q WHERE 1 = 1"]
    args = []
    if subject_id:
        sql.append("AND q.subject_id = ?")
        args.append(subject_id)
    if qtype:
        sql.append("AND q.qtype = ?")
        args.append(qtype)
    if keyword:
        sql.append(LIKE_CLAUSE)
        like = _like(keyword)
        args.extend([like, like, like])
    row = get_conn().execute(" ".join(sql), args).fetchone()
    return row["c"] if row else 0

def qtype_counts():
    rows = get_conn().execute(
        "SELECT qtype, COUNT(*) AS c FROM question GROUP BY qtype").fetchall()
    return {row["qtype"]: row["c"] for row in rows}

def subject_question_counts():
    rows = get_conn().execute(
        "SELECT subject_id, COUNT(*) AS c FROM question GROUP BY subject_id").fetchall()
    return {row["subject_id"]: row["c"] for row in rows}

def due_questions(limit=50, subject_id=None):
    pid = active_profile_id()
    sql = [
        "SELECT q.*, s.name AS subject_name, c.name AS chapter_name,",
        "  rs.next_date, rs.interval_days, rs.ease, rs.streak",
        "FROM question q",
        "JOIN review_state rs ON rs.question_id = q.id AND rs.profile_id = ?",
        "LEFT JOIN subject s ON s.id = q.subject_id",
        "LEFT JOIN chapter c ON c.id = q.chapter_id",
        "WHERE rs.next_date <= ?",
    ]
    args = [pid, today_str()]
    if subject_id:
        sql.append("AND q.subject_id = ?")
        args.append(subject_id)
    sql.append("ORDER BY RANDOM() LIMIT ?")
    args.append(int(limit))
    rows = get_conn().execute(" ".join(sql), args).fetchall()
    return [_row_to_question(r) for r in rows]

def due_count(subject_id=None):
    pid = active_profile_id()
    sql = ("SELECT COUNT(*) AS c FROM review_state rs "
           "JOIN question q ON q.id = rs.question_id "
           "WHERE rs.profile_id = ? AND rs.next_date <= ?")
    args = [pid, today_str()]
    if subject_id:
        sql += " AND q.subject_id = ?"
        args.append(subject_id)
    row = get_conn().execute(sql, args).fetchone()
    return row["c"] if row else 0

def review_plan(subject_id=None):

    limit = max(1, int(config.get_user("daily_review_limit", 80)))
    sql = ("SELECT COUNT(*) AS c FROM answer_record r "
           "JOIN question q ON q.id = r.question_id "
           "WHERE r.profile_id = ? AND r.reason = 'review' AND r.answered_at >= ?")
    args = [active_profile_id(), today_str()]
    if subject_id:
        sql += " AND q.subject_id = ?"
        args.append(subject_id)
    done = get_conn().execute(sql, args).fetchone()["c"]
    due = due_count(subject_id)
    return {"limit": limit, "done": done, "due": due,
            "available": min(due, max(0, limit - done))}

def get_review_state(qid):
    row = get_conn().execute(
        "SELECT * FROM review_state WHERE profile_id = ? AND question_id = ?",
        (active_profile_id(), qid)
    ).fetchone()
    return dict(row) if row else None

def save_review_state(qid, state):
    pid = active_profile_id()
    conn = get_conn()
    quality = state.get("last_quality")
    now = now_str()
    values = (state["next_date"], state["interval_days"], state["ease"],
              state["streak"], state["lapses"], state["reviews"], quality, now)
    cur = conn.execute(
        "UPDATE review_state SET next_date = ?, interval_days = ?, ease = ?, "
        "streak = ?, lapses = ?, reviews = ?, last_quality = ?, last_review = ? "
        "WHERE profile_id = ? AND question_id = ?",
        values + (pid, qid),
    )
    if cur.rowcount == 0:
        conn.execute(
            "INSERT INTO review_state(profile_id, question_id, next_date, "
            "interval_days, ease, streak, lapses, reviews, last_quality, last_review) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (pid, qid) + values,
        )
    conn.commit()

def record_answer(qid, user_answer, is_correct, cost_ms=0, reason=""):
    conn = get_conn()
    conn.execute(
        "INSERT INTO answer_record(profile_id, question_id, answered_at, "
        "user_answer, is_correct, cost_ms, reason) VALUES(?, ?, ?, ?, ?, ?, ?)",
        (active_profile_id(), qid, now_str(), user_answer or "",
         1 if is_correct else 0, int(cost_ms), reason or ""),
    )
    conn.commit()

def backup_db(target_path=None):
    config.ensure_dirs()
    auto = target_path is None
    if auto:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_path = os.path.join(config.backup_dir(), "review_{}.db".format(stamp))
    target_path = os.path.abspath(target_path)
    if target_path == os.path.abspath(config.DB_PATH):
        raise ValueError("备份文件不能和当前数据库是同一个文件")

    unlocked = set(_unlocked_profiles)
    close_conn()
    try:
        shutil.copy2(config.DB_PATH, target_path)
    finally:
        get_conn()
        _unlocked_profiles.update(unlocked)
    log.info("备份数据库 -> %s", target_path)
    if auto:
        _prune_backups()
    return target_path

BACKUP_KEEP = 10

def _prune_backups():
    folder = config.backup_dir()
    if not os.path.isdir(folder):
        return
    backups = sorted(
        (name for name in os.listdir(folder)
         if name.startswith("review_") and name.endswith(".db")),
        key=lambda name: os.path.getmtime(os.path.join(folder, name)),
        reverse=True,
    )
    for name in backups[BACKUP_KEEP:]:
        try:
            os.remove(os.path.join(folder, name))
        except OSError as exc:
            log.warning("清理旧备份失败 %s: %s", name, exc)

def _is_review_database(path):
    required = {"profile", "subject", "chapter", "question",
                "answer_record", "review_state"}
    try:
        conn = sqlite3.connect(path)
        try:
            tables = {row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
            if not required.issubset(tables):
                return False
            check = conn.execute("PRAGMA integrity_check").fetchone()
            return bool(check and check[0] == "ok")
        finally:
            conn.close()
    except (sqlite3.DatabaseError, OSError):
        return False

def restore_db(source_path):
    global _active_profile_id
    source_path = os.path.abspath(source_path)
    if not os.path.exists(source_path):
        raise ValueError("备份文件不存在")
    if source_path == os.path.abspath(config.DB_PATH):
        raise ValueError("备份文件不能是当前正在使用的数据库")
    if not _is_review_database(source_path):
        raise ValueError("这个文件不是本软件的数据库")
    close_conn()
    try:
        shutil.copy2(source_path, config.DB_PATH)
    finally:
        _active_profile_id = None
        _unlocked_profiles.clear()
        get_conn()
    log.info("恢复数据库 <- %s", source_path)

def switch_database(new_path, move_current=True):
    global _active_profile_id
    old_path = os.path.abspath(config.DB_PATH)
    new_path = os.path.abspath(new_path)
    if new_path == old_path:
        return False

    close_conn()
    folder = os.path.dirname(new_path)
    if folder:
        os.makedirs(folder, exist_ok=True)

    moved = False
    try:
        if move_current and os.path.exists(old_path) and not os.path.exists(new_path):

            shutil.move(old_path, new_path)
            moved = True
        config.set_db_path(new_path)
        config.set_user("active_profile", "")
        _active_profile_id = None
        _unlocked_profiles.clear()
        get_conn()
    except Exception:
        config.set_db_path(old_path)
        config.set_user("active_profile", "")
        _active_profile_id = None
        _unlocked_profiles.clear()
        if moved and os.path.exists(new_path) and not os.path.exists(old_path):
            shutil.move(new_path, old_path)
        get_conn()
        log.exception("切换数据库失败，已还原 %s", old_path)
        raise
    log.info("切换数据库 -> %s", new_path)
    return True

def database_size():
    if os.path.exists(config.DB_PATH):
        return os.path.getsize(config.DB_PATH)
    return 0
