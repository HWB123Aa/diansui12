from . import applog
from .qbank import build_bank

BANK = build_bank()
log = applog.get_logger("bank")

def _seed():
    from . import db

    existing = {item["name"]: item["id"] for item in db.list_subjects()}
    all_stems = db.all_stems()
    added = 0
    for block in BANK:
        name = block["subject"]
        subject_id = existing.get(name)
        if subject_id is None:
            subject_id = db.add_subject(name)
            existing[name] = subject_id
            chapters = {}
        else:
            chapters = {c["name"]: c["id"] for c in db.list_chapters(subject_id)}

        rows = []
        for chapter in block["chapters"]:
            chapter_id = chapters.get(chapter["name"])
            if chapter_id is None:
                chapter_id = db.add_chapter(subject_id, chapter["name"])
                chapters[chapter["name"]] = chapter_id
            for item in chapter["questions"]:
                if item["stem"] in all_stems:
                    continue
                rows.append({
                    "subject_id": subject_id,
                    "chapter_id": chapter_id,
                    "qtype": item["qtype"],
                    "stem": item["stem"],
                    "options": item.get("options") or [],
                    "answer": item["answer"],
                    "analysis": item.get("analysis") or "",
                    "tags": item.get("tags") or "",
                })
                all_stems.add(item["stem"])
        if rows:
            db.add_questions_bulk(rows)
            added += len(rows)
    db.dedupe_questions()
    if added:
        log.info("内置题库补入 %s 题", added)
    return added

def seed_missing():
    return _seed()

restore_missing = seed_missing

def missing_count():
    from . import db

    all_stems = db.all_stems()
    missing = 0
    for block in BANK:
        for chapter in block["chapters"]:
            for item in chapter["questions"]:
                if item["stem"] not in all_stems:
                    missing += 1
    return missing

def total_questions():
    return sum(len(ch["questions"]) for block in BANK for ch in block["chapters"])

def sync_bank():
    from . import db

    changed = 0
    for block in BANK:
        subject = next((s for s in db.list_subjects()
                        if s["name"] == block["subject"]), None)
        if subject is None:
            continue
        subject_id = subject["id"]
        chapters = {c["name"]: c["id"] for c in db.list_chapters(subject_id)}
        existing = {}
        for q in db.list_questions(subject_id=subject_id, with_stats=False):
            existing[q["stem"]] = q
        for chapter in block["chapters"]:
            chapter_id = chapters.get(chapter["name"])
            if chapter_id is None:
                chapter_id = db.add_chapter(subject_id, chapter["name"])
                chapters[chapter["name"]] = chapter_id
            for item in chapter["questions"]:
                q = existing.get(item["stem"])
                if q is None:
                    continue
                if (q.get("qtype") == item["qtype"]
                        and list(q.get("options") or []) == list(item.get("options") or [])
                        and q.get("answer") == item["answer"]
                        and (q.get("analysis") or "") == (item.get("analysis") or "")
                        and (q.get("tags") or "") == (item.get("tags") or "")):
                    continue
                db.update_question(q["id"], {
                    "subject_id": subject_id,
                    "chapter_id": chapter_id,
                    "qtype": item["qtype"],
                    "stem": item["stem"],
                    "options": item.get("options") or [],
                    "answer": item["answer"],
                    "analysis": item.get("analysis") or "",
                    "tags": item.get("tags") or "",
                })
                changed += 1
    if changed:
        log.info("同步内置题库修正 %s 题", changed)
    return changed
