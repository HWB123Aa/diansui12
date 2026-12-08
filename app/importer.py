import csv
import io
import os

from . import applog, config, db

log = applog.get_logger("importer")

HEADER = ["科目", "章节", "题型", "题干", "选项A", "选项B", "选项C", "选项D",
          "选项E", "选项F", "答案", "解析", "标签"]

TYPE_ALIAS = {
    "单选": "single", "单选题": "single", "single": "single",
    "多选": "multiple", "多选题": "multiple", "multiple": "multiple",
    "判断": "judge", "判断题": "judge", "judge": "judge",
    "填空": "blank", "填空题": "blank", "blank": "blank",
    "简答": "short", "简答题": "short", "short": "short",
    "计算": "calc", "计算题": "calc", "calc": "calc",
    "排序": "order", "排序题": "order", "order": "order",
}

def _open_csv(path):
    with open(path, "rb") as handle:
        raw = handle.read()
    for encoding in ("utf-8-sig", "gbk"):
        try:
            return io.StringIO(raw.decode(encoding))
        except UnicodeDecodeError:
            continue
    raise ValueError("文件编码识别不了，请另存为 UTF-8 或 GBK")

def _subject_id(name):
    name = (name or "").strip()
    if not name:
        raise ValueError("科目不能为空")
    return db.subject_id_of(name) or db.add_subject(name)

def _chapter_id(subject_id, name):
    name = (name or "").strip()
    if not name:
        return None
    for item in db.list_chapters(subject_id):
        if item["name"] == name:
            return item["id"]
    return db.add_chapter(subject_id, name)

def import_csv(path):
    added = 0
    skipped = 0
    errors = []

    handle = _open_csv(path)
    try:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("文件是空的，没读到表头")
        missing = [h for h in ("科目", "题型", "题干", "答案")
                   if h not in reader.fieldnames]
        if missing:
            raise ValueError("缺少必需列：{}".format("、".join(missing)))


        known = {}

        for index, row in enumerate(reader, start=2):
            try:
                subject = (row.get("科目") or "").strip()
                stem = (row.get("题干") or "").strip()
                if not subject and not stem:
                    continue
                type_text = (row.get("题型") or "").strip()
                qtype = TYPE_ALIAS.get(type_text)
                if not qtype:
                    raise ValueError("题型「{}」不认识".format(type_text))

                options = []
                if qtype in ("single", "multiple", "order"):
                    for letter in ("A", "B", "C", "D", "E", "F"):
                        value = (row.get("选项" + letter) or "").strip()
                        if value:
                            options.append(value)
                    if len(options) < 2:
                        raise ValueError("选择题至少要有两个选项")

                answer = (row.get("答案") or "").strip()

                data = {
                    "subject_id": subject,
                    "chapter_id": None,
                    "qtype": qtype,
                    "stem": stem,
                    "options": options,
                    "answer": answer,
                    "analysis": (row.get("解析") or "").strip(),
                    "tags": (row.get("标签") or "").strip(),
                }
                db.prepare_question(data)
                subject_id = _subject_id(subject)
                if subject_id not in known:
                    known[subject_id] = db.stems_of_subject(subject_id)
                if stem in known[subject_id]:
                    raise ValueError("这个科目下已经有相同题干")
                data["subject_id"] = subject_id
                data["chapter_id"] = _chapter_id(subject_id, row.get("章节"))
                db.add_question(data)
                known[subject_id].add(stem)
                added += 1
            except Exception as exc:
                skipped += 1
                if len(errors) < 20:
                    errors.append("第 {} 行：{}".format(index, exc))
    finally:
        handle.close()

    log.info("导入 CSV %s：新增 %s 题，跳过 %s 行",
             os.path.basename(path), added, skipped)
    return added, skipped, errors

def export_csv(path):
    questions = db.list_questions(with_stats=False)
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        for q in questions:
            options = q.get("options") or []
            row = [
                q.get("subject_name") or "",
                q.get("chapter_name") or "",
                config.QTYPE_LABEL.get(q["qtype"], q["qtype"]),
                q["stem"],
            ]
            for idx in range(6):
                row.append(options[idx] if idx < len(options) else "")
            row.extend([q["answer"], q.get("analysis") or "", q.get("tags") or ""])
            writer.writerow(row)
    log.info("导出题库 %s：%s 题", os.path.basename(path), len(questions))
    return len(questions)

def write_template(path):
    rows = [
        ["电路分析基础", "直流电路", "单选题",
         "两个 10Ω 电阻并联，等效电阻是多少？", "5Ω", "10Ω", "20Ω", "0.5Ω", "", "", "A",
         "并联公式 1/R = 1/10 + 1/10。", "基础"],
        ["电路分析基础", "直流电路", "判断题",
         "叠加定理可以直接用来计算功率。", "", "", "", "", "", "", "错",
         "功率与电流是平方关系，不能直接叠加。", "基础"],
        ["单片机与嵌入式", "开发与调试", "排序题",
         "把单片机开发流程排成正确顺序。",
         "编译工程", "新建工程", "下载调试", "编写代码", "", "", "BDAC",
         "先建工程，再写代码，编译后下载调试。", "实训"],
    ]
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        writer.writerows(rows)
    return path
