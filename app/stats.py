from datetime import date, timedelta

from . import db
from .scheduler import mastery_level

def overview():
    conn = db.get_conn()
    pid = db.active_profile_id()
    total = conn.execute("SELECT COUNT(*) AS c FROM question").fetchone()["c"]
    answered = conn.execute(
        "SELECT COUNT(*) AS c FROM answer_record WHERE profile_id = ?", (pid,)
    ).fetchone()["c"]
    correct = conn.execute(
        "SELECT COUNT(*) AS c FROM answer_record "
        "WHERE profile_id = ? AND is_correct = 1", (pid,)
    ).fetchone()["c"]
    reviewed = conn.execute(
        "SELECT COUNT(*) AS c FROM review_state "
        "WHERE profile_id = ? AND reviews > 0", (pid,)
    ).fetchone()["c"]
    due = db.review_plan()["available"]
    today = date.today().isoformat()
    today_row = conn.execute(
        "SELECT COUNT(*) AS c, IFNULL(SUM(is_correct), 0) AS ok "
        "FROM answer_record WHERE profile_id = ? AND substr(answered_at, 1, 10) = ?",
        (pid, today),
    ).fetchone()

    return {
        "total": total,
        "answered": answered,
        "correct": correct,
        "accuracy": round(correct * 100.0 / answered, 1) if answered else 0.0,
        "reviewed": reviewed,
        "due": due,
        "today_answered": today_row["c"],
        "today_correct": today_row["ok"],
    }

def daily_trend(days=7):
    conn = db.get_conn()
    pid = db.active_profile_id()
    start = date.today() - timedelta(days=days - 1)
    rows = conn.execute(
        "SELECT substr(answered_at, 1, 10) AS d, COUNT(*) AS c, "
        "IFNULL(SUM(is_correct), 0) AS ok "
        "FROM answer_record WHERE profile_id = ? "
        "AND substr(answered_at, 1, 10) >= ? "
        "GROUP BY d",
        (pid, start.isoformat()),
    ).fetchall()
    bucket = {r["d"]: (r["c"], r["ok"]) for r in rows}

    result = []
    for i in range(days):
        day = start + timedelta(days=i)
        key = day.isoformat()
        count, ok = bucket.get(key, (0, 0))
        result.append({
            "date": key,
            "label": "{}/{}".format(day.month, day.day),
            "count": count,
            "correct": ok,
            "rate": round(ok * 100.0 / count, 1) if count else 0.0,
        })
    return result

def accuracy_by_chapter(limit=None):
    conn = db.get_conn()
    pid = db.active_profile_id()
    rows = conn.execute(
        "SELECT s.name AS subject, IFNULL(c.name, '未分类') AS chapter, "
        "COUNT(*) AS total, IFNULL(SUM(r.is_correct), 0) AS ok "
        "FROM answer_record r "
        "JOIN question q ON q.id = r.question_id "
        "LEFT JOIN subject s ON s.id = q.subject_id "
        "LEFT JOIN chapter c ON c.id = q.chapter_id "
        "WHERE r.profile_id = ? "
        "GROUP BY q.subject_id, q.chapter_id, s.name, c.name "
        "ORDER BY total DESC",
        (pid,),
    ).fetchall()
    data = []
    for r in rows:
        data.append({
            "chapter": "{} · {}".format(r["subject"], r["chapter"]),
            "total": r["total"],
            "correct": r["ok"],
            "rate": round(r["ok"] * 100.0 / r["total"], 1),
        })
    return data[:limit] if limit else data

def weak_chapters(limit=6, min_answers=2):
    data = [d for d in accuracy_by_chapter() if d["total"] >= min_answers]
    data.sort(key=lambda d: (d["rate"], -d["total"]))
    return data[:limit]

def subject_summary():
    conn = db.get_conn()
    pid = db.active_profile_id()
    rows = conn.execute(
        "SELECT s.name AS subject, COUNT(DISTINCT q.id) AS total, "
        "COUNT(r.id) AS answered, IFNULL(SUM(r.is_correct), 0) AS ok "
        "FROM subject s "
        "LEFT JOIN question q ON q.subject_id = s.id "
        "LEFT JOIN answer_record r ON r.question_id = q.id AND r.profile_id = ? "
        "GROUP BY s.id ORDER BY s.sort, s.id",
        (pid,),
    ).fetchall()
    return [{
        "subject": r["subject"],
        "total": r["total"],
        "answered": r["answered"],
        "rate": round(r["ok"] * 100.0 / r["answered"], 1) if r["answered"] else 0,
    } for r in rows]

def mastery_distribution():
    rows = db.get_conn().execute(
        "SELECT last_quality, interval_days, streak FROM review_state "
        "WHERE profile_id = ? AND reviews > 0",
        (db.active_profile_id(),),
    ).fetchall()

    counts = {0: 0, 1: 0, 2: 0, 3: 0}
    for r in rows:
        counts[mastery_level(dict(r))] += 1
    return counts
