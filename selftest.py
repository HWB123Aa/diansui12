import ctypes
import os
import shutil
import sys
import tempfile
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import config

_TMP = tempfile.mkdtemp(prefix="cuoti_test_")
_ORIG_DB = config.get_user("db_path")
config.DATA_DIR = _TMP
config.DB_PATH = os.path.join(_TMP, "test.db")

from app import bank, db, grader, importer, scheduler, stats  # noqa: E402


def check(name, condition, detail=""):
    flag = "OK  " if condition else "FAIL"
    print("[{}] {}{}".format(flag, name, ("  -> " + detail) if detail and not condition else ""))
    if not condition:
        raise SystemExit(1)


def test_bank():
    total = bank.total_questions()
    per_subject = {b["subject"]: sum(len(ch["questions"]) for ch in b["chapters"])
                   for b in bank.BANK}
    chapters_per = {b["subject"]: len(b["chapters"]) for b in bank.BANK}
    check("每科题目不少于 50 道", min(per_subject.values()) >= 50,
          str(min(per_subject.values())))
    check("每科章节不少于 6 章", min(chapters_per.values()) >= 6,
          str(min(chapters_per.values())))
    stems = set()
    for block in bank.BANK:
        for chapter in block["chapters"]:
            for item in chapter["questions"]:
                stems.add(item["stem"])
    check("跨专题无重复题干", len(stems) == total, str(len(stems)))
    added = bank.seed_missing()
    check("首次载入完整题库", added == total, str(added))
    check("十二个专题", len(db.list_subjects()) == 12, str(len(db.list_subjects())))
    check("重复载入不重复加题", bank.seed_missing() == 0)
    check("完整题库没有缺口", bank.missing_count() == 0, str(bank.missing_count()))
    victim = db.list_questions(limit=1)[0]
    db.delete_question(victim["id"])
    check("删掉内置题能识别缺口", bank.missing_count() == 1,
          str(bank.missing_count()))
    check("手动恢复内置题", bank.restore_missing() == 1)
    check("恢复后无缺口", bank.missing_count() == 0)
    check("恢复后总数不变", db.count_questions() == total, str(db.count_questions()))
    kinds = {q["qtype"] for q in db.list_questions()}
    check("七种题型齐全", kinds == {"single", "multiple", "judge", "blank",
                                     "short", "calc", "order"}, str(kinds))


def test_order_layout():
    from app.qbank import base

    steps = ["断开电源", "选择电阻档并短接表笔调零", "表笔接电阻两端", "读数"]
    item = base.order("排序题不应该按原样排列", steps, "照操作先后。", "测试")
    shown = item["options"]
    answer = item["answer"]
    check("排序题答案不是 ABCD", answer != "ABCD", answer)
    letters = "".join(chr(ord("A") + i) for i in range(len(shown)))
    check("排序题答案覆盖全部选项", sorted(answer) == sorted(letters), answer)
    arranged = [shown[ord(ch) - ord("A")] for ch in answer]
    check("按答案能还原正确顺序", arranged == steps, str(arranged))

    bad = []
    for block in bank.BANK:
        for chapter in block["chapters"]:
            for q in chapter["questions"]:
                if q["qtype"] != "order":
                    continue
                options = q["options"]
                letters = "".join(chr(ord("A") + i) for i in range(len(options)))
                if q["answer"] == letters or sorted(q["answer"]) != sorted(letters):
                    bad.append(q["stem"])
    check("内置排序题没有原样答案", not bad, str(bad[:2]))


def test_basic_data():
    sid = db.add_subject("测试科目")
    cid = db.add_chapter(sid, "测试章节")
    q1 = db.add_question({
        "subject_id": sid, "chapter_id": cid, "qtype": "single",
        "stem": "测试用 TCP 握手次数是几次？",
        "options": ["一次", "两次", "三次", "四次"], "answer": "C",
        "analysis": "三次握手", "tags": "基础",
    })
    q2 = db.add_question({
        "subject_id": sid, "chapter_id": cid, "qtype": "judge",
        "stem": "UDP 是面向连接的协议。", "options": [], "answer": "错",
    })
    q3 = db.add_question({
        "subject_id": sid, "chapter_id": None, "qtype": "multiple",
        "stem": "以下属于传输层协议的有？",
        "options": ["TCP", "UDP", "IP", "ICMP"], "answer": "AB",
    })
    q4 = db.add_question({
        "subject_id": sid, "chapter_id": cid, "qtype": "blank",
        "stem": "TCP 首部最小长度是____字节。", "options": [], "answer": "20|二十",
    })
    q5 = db.add_question({
        "subject_id": sid, "chapter_id": cid, "qtype": "order",
        "stem": "把建立连接的过程排好序。",
        "options": ["发送 SYN", "收到 SYN+ACK", "发送 ACK", "传输数据"],
        "answer": "ABCD",
    })
    check("新增题目", db.count_questions() == bank.total_questions() + 5,
          str(db.count_questions()))
    check("科目章节", len(db.list_chapters(sid)) == 1)
    return sid, cid, [q1, q2, q3, q4, q5]


def test_grader(ids):
    q1, q2, q3, q4, q5 = [db.get_question(i) for i in ids]
    check("单选判对", grader.grade(q1, "C") is True)
    check("单选判错", grader.grade(q1, "B") is False)
    check("判断判对", grader.grade(q2, "错") is True)
    check("多选顺序无关", grader.grade(q3, "BA") is True)
    check("多选少选算错", grader.grade(q3, "A") is False)
    check("填空别名", grader.grade(q4, "二十") is True)
    check("填空空白算错", grader.grade(q4, "  ") is False)
    check("排序题判对", grader.grade(q5, "ABCD") is True)
    check("排序题判错", grader.grade(q5, "ABDC") is False)
    check("答案展示", "C. 三次" in grader.answer_display(q1), grader.answer_display(q1))


def test_scheduler(ids):
    state = db.get_review_state(ids[0])
    s0 = scheduler.next_state(dict(state), 0)
    check("生疏当天再来", s0["interval_days"] == 0 and s0["next_date"] == db.today_str())
    s1 = scheduler.next_state(dict(state), 1)
    check("初记明天", s1["interval_days"] == 1)
    s2 = scheduler.next_state(dict(state), 2)
    check("熟悉间隔 3 天以内", 0 < s2["interval_days"] <= 3)
    s3 = scheduler.next_state(dict(state), 3)
    check("熟练间隔更长", s3["interval_days"] >= 3)
    check("难度因子有下限", s0["ease"] >= scheduler.MIN_EASE)
    check("自评跟随所选档位", scheduler.mastery_level(s1) == 1 and scheduler.mastery_level(s3) == 3)
    check("旧记录按间隔估算", scheduler.mastery_level({"interval_days": 30, "streak": 4}) == 3)


def test_records_and_stats(ids):
    before = stats.overview()
    db.record_answer(ids[0], "C", True, 3200)
    db.record_answer(ids[0], "B", False, 4100)
    db.record_answer(ids[1], "错", True, 2100)
    db.record_answer(ids[2], "AB", True, 5200)
    db.record_answer(ids[3], "20", False, 6000)

    data = stats.overview()
    check("总题数", data["total"] == bank.total_questions() + 5, str(data["total"]))
    check("作答次数 +5", data["answered"] == before["answered"] + 5, str(data["answered"]))
    check("今日作答", data["today_answered"] == 5)
    check("正确率有值", 0 <= data["accuracy"] <= 100, str(data["accuracy"]))

    trend = stats.daily_trend(14)
    check("趋势 14 天", len(trend) == 14)
    check("今日柱有数", trend[-1]["count"] == 5, str(trend[-1]))

    chapters = stats.accuracy_by_chapter(limit=8)
    check("章节统计不超过 8 行", len(chapters) <= 8)
    check("薄弱章节", isinstance(stats.weak_chapters(3), list))

    dist = stats.mastery_distribution()
    check("掌握度分布不超总数", sum(dist.values()) <= len(db.list_questions()),
          str(dist))
    check("科目汇总", len(stats.subject_summary()) == len(db.list_subjects()))


def test_profiles(ids):
    base = stats.overview()
    total = db.count_questions()
    second = db.create_profile("隔离测试")
    db.set_active_profile(second["id"])
    check("新档案从零开始", stats.overview()["answered"] == 0)
    check("新档案题库完整", db.count_questions() == total, str(db.count_questions()))
    db.record_answer(ids[0], "C", True, 100)
    check("新档案有独立记录", stats.overview()["answered"] == 1)
    db.set_active_profile(1)
    check("旧档案记录不受影响", stats.overview()["answered"] == base["answered"],
          "{} vs {}".format(stats.overview()["answered"], base["answered"]))
    db.delete_profile(second["id"])
    check("删除档案后保留默认", len(db.list_profiles()) == 1)


def test_profile_lock():
    db.set_active_profile(1)
    locked = db.create_profile("加锁测试", "abc12345")
    pid = locked["id"]
    check("新建带锁档案", locked["locked"] is True, str(locked))
    check("对外不返回密码哈希", "password_hash" not in locked, str(locked))
    check("错误密码不通过", db.verify_profile_password(pid, "wrong") is False)
    check("正确密码通过", db.verify_profile_password(pid, "abc12345") is True)

    row = db.get_conn().execute(
        "SELECT password_hash FROM profile WHERE id = ?", (pid,)).fetchone()
    stored = row["password_hash"]
    check("数据库只存哈希", "abc12345" not in stored and
          stored.startswith("pbkdf2_sha256$"), stored)

    db.lock_profile(pid)
    db.close_conn()
    db.get_conn()
    db.set_active_profile(1)
    try:
        db.set_active_profile(pid)
        blocked = False
    except PermissionError:
        blocked = True
    check("重开连接未解锁不能进入", blocked)
    check("错误密码不能解锁", db.unlock_profile(pid, "bad") is False)
    check("正确密码可以解锁", db.unlock_profile(pid, "abc12345") is True)
    db.set_active_profile(pid)
    check("解锁后可以进入", db.active_profile_id() == pid)

    try:
        db.set_profile_password(pid, "newpass1", "bad")
        changed = False
    except PermissionError:
        changed = True
    check("改密码要旧密码", changed)
    db.set_profile_password(pid, "newpass1", "abc12345")
    check("旧密码失效", db.verify_profile_password(pid, "abc12345") is False)
    check("新密码生效", db.verify_profile_password(pid, "newpass1") is True)

    try:
        db.rename_profile(pid, "改名测试")
        renamed = False
    except PermissionError:
        renamed = True
    check("改档案名要密码", renamed)
    db.rename_profile(pid, "改名测试", "newpass1")
    check("带密码改名成功", db.get_profile(pid)["name"] == "改名测试")

    db.lock_profile(pid)
    db.set_active_profile(1)
    try:
        db.delete_profile(pid)
        deleted = False
    except PermissionError:
        deleted = True
    check("删带锁档案要密码", deleted)
    db.delete_profile(pid, "newpass1")
    check("带密码可以删除", db.get_profile(pid) is None)


def test_sql_injection():
    evil = "测试'); DROP TABLE question; --"
    sid = db.add_subject(evil)
    check("恶意科目名只当文本", db.count_questions() > 0)
    qid = db.add_question({
        "subject_id": sid, "chapter_id": None, "qtype": "single",
        "stem": "1' OR '1'='1", "options": ["A", "B"], "answer": "A",
        "analysis": "'; DELETE FROM question; --",
    })
    check("恶意题干只当文本", db.get_question(qid)["stem"] == "1' OR '1'='1")
    db.list_questions(keyword="' OR 1=1 --")
    check("恶意搜索不删表", db.count_questions() > 0)
    db.delete_subject(sid)


def test_import_export():
    total = db.count_questions()
    export_path = os.path.join(_TMP, "out.csv")
    check("导出条数", importer.export_csv(export_path) == total)

    template = os.path.join(_TMP, "template.csv")
    importer.write_template(template)
    added, skipped, errors = importer.import_csv(template)
    check("模板导入 3 条", added == 3 and skipped == 0,
          "{} {} {}".format(added, skipped, errors))
    check("导入后总数", db.count_questions() == total + 3, str(db.count_questions()))

    order_qs = [q for q in db.list_questions() if q["qtype"] == "order"
                and len(q["options"]) == 4]
    check("排序题导入保留选项", bool(order_qs), str(len(order_qs)))
    judge_qs = [q for q in db.list_questions() if q["qtype"] == "judge"]
    check("判断题答案归一", bool(judge_qs) and all(q["answer"] in ("对", "错") for q in judge_qs),
          str([q["answer"] for q in judge_qs[:5]]))

    judge_path = os.path.join(_TMP, "judge.csv")
    with open(judge_path, "w", encoding="utf-8-sig") as handle:
        handle.write("科目,题型,题干,答案\n测试,判断题,这是一道测试判断题,正确\n")
    added_j, skipped_j, _ = importer.import_csv(judge_path)
    check("正确也能导入", added_j == 1 and skipped_j == 0,
          "{} {}".format(added_j, skipped_j))
    check("正确归一为对", db.list_questions(keyword="测试判断题")[0]["answer"] == "对")

    bad = os.path.join(_TMP, "bad.csv")
    with open(bad, "w", encoding="utf-8-sig") as handle:
        handle.write("科目,题型,题干,答案\n测试,怪题型,题目,A\n")
    added2, skipped2, errors2 = importer.import_csv(bad)
    check("坏题型被跳过", added2 == 0 and skipped2 == 1 and errors2,
          "{} {}".format(added2, errors2))


def test_backup_and_switch():
    path = db.backup_db()
    check("备份文件存在", os.path.exists(path))

    not_db = os.path.join(_TMP, "notdb.db")
    with open(not_db, "w", encoding="utf-8") as handle:
        handle.write("这不是数据库")
    try:
        db.restore_db(not_db)
        rejected = False
    except ValueError:
        rejected = True
    check("非数据库文件拒绝恢复", rejected)

    before = db.count_questions()
    db.delete_question(db.list_questions(limit=1)[0]["id"])
    db.restore_db(path)
    check("恢复后数量回来", db.count_questions() == before)

    new_path = os.path.join(_TMP, "moved", "data.db")
    db.switch_database(new_path, move_current=True)
    check("换库后能打开", os.path.exists(new_path) and db.count_questions() == before)
    check("配置记住新位置", config.get_user("db_path") == new_path)
    check("数据大小可读", db.database_size() > 0)
    db.switch_database(os.path.join(_TMP, "test.db"), move_current=True)


def test_guards():
    sid = db.add_subject("事务测试")
    try:
        db.add_subject("事务测试")
        duplicate = False
    except ValueError:
        duplicate = True
    check("重复科目不会留下事务", duplicate)
    added = db.add_questions_bulk([{
        "subject_id": sid, "chapter_id": None, "qtype": "single",
        "stem": "事务之后还能不能正常加题？", "options": ["能", "不能"],
        "answer": "A", "analysis": "能。",
    }])
    check("重复科目之后还能批量加题", len(added) == 1)

    total = db.count_questions()
    q = db.list_questions(limit=1)[0]
    try:
        db.update_question(q["id"], {
            "subject_id": q["subject_id"], "chapter_id": q.get("chapter_id"),
            "qtype": "single", "stem": q["stem"],
            "options": q.get("options") or [], "answer": "AB",
        })
        rejected = False
    except ValueError:
        rejected = True
    check("非法单选答案被拒绝", rejected)
    check("非法更新不改原题", db.get_question(q["id"])["stem"] == q["stem"])

    bad_path = os.path.join(_TMP, "bad_answer.csv")
    with open(bad_path, "w", encoding="utf-8-sig") as handle:
        handle.write("科目,题型,题干,选项A,选项B,选项C,答案\n"
                     "坏答案科目,单选题,测试单选题,甲,乙,丙,AB\n"
                     "坏答案科目,排序题,测试排序题,甲,乙,丙,AB\n")
    added_bad, skipped_bad, _ = importer.import_csv(bad_path)
    check("非法答案导入被跳过", added_bad == 0 and skipped_bad == 2)
    check("非法导入不创建科目", "坏答案科目" not in {
        s["name"] for s in db.list_subjects()})

    try:
        db.backup_db(config.DB_PATH)
        same_file = False
    except ValueError:
        same_file = True
    check("备份不能覆盖当前库", same_file)
    check("备份失败后还能读库", db.count_questions() == total)

    old_path = config.DB_PATH
    new_path = os.path.join(_TMP, "switch_fail", "data.db")
    real_get_conn = db.get_conn
    calls = [0]

    def flaky_get_conn():
        calls[0] += 1
        if calls[0] == 1:
            raise RuntimeError("模拟打开失败")
        return real_get_conn()

    db.get_conn = flaky_get_conn
    try:
        db.switch_database(new_path, move_current=True)
        switched = True
    except RuntimeError:
        switched = False
    finally:
        db.get_conn = real_get_conn
    check("换库失败不会假装成功", not switched)
    check("换库失败原文件还在", os.path.exists(old_path))
    check("换库失败数据还在", db.count_questions() == total)
    check("换库失败配置还原", config.DB_PATH == old_path)

    db.delete_subject(sid)
    check("清理测试科目", db.count_questions() == total - 1)


def test_review_plan(ids):
    old = config.get_user("daily_review_limit", 80)
    config.set_user("daily_review_limit", 3)
    try:
        for qid in ids[:5]:
            db.save_review_state(qid, {"next_date": db.today_str(), "interval_days": 0,
                                       "ease": 2.5, "streak": 0, "lapses": 0, "reviews": 0,
                                       "last_review": None})
        plan = db.review_plan()
        check("复习配额初始为上限", plan["available"] == 3 and plan["due"] >= 5, str(plan))
        for qid in ids[:3]:
            db.record_answer(qid, "A", True, 100, "review")
        plan = db.review_plan()
        check("复习满额后不再出题", plan["available"] == 0 and plan["done"] == 3, str(plan))
        check("满额时到期队列为空", db.due_questions(limit=plan["available"]) == [])
        config.set_user("daily_review_limit", 10)
        check("调高上限后恢复出题", db.review_plan()["available"] == 7, str(db.review_plan()))
        sid = db.get_question(ids[0])["subject_id"]
        picked = db.due_questions(limit=20, subject_id=sid)
        check("按科目抽题只出该科目",
              picked and all(q["subject_id"] == sid for q in picked), str(len(picked)))
    finally:
        config.set_user("daily_review_limit", old)


def _gone(widget):
    try:
        return not widget.winfo_exists()
    except tk.TclError:
        return True


def test_gui():
    from app.ui.main_window import MainWindow
    from app.ui.profile_dialog import ProfileDialog, StartupChooser
    profiles = db.list_profiles()
    startup = StartupChooser()
    startup.update()
    startup._done(profiles[0])
    check("启动档案窗口点进入后关闭", _gone(startup) and startup.chosen["id"] == profiles[0]["id"])
    startup = StartupChooser()
    startup.update()
    startup._cancel()
    check("启动档案窗口点关闭后退出", _gone(startup) and startup.chosen is None)

    app = MainWindow()
    app.update_idletasks()
    app.update()
    dialog = ProfileDialog(app, on_done=lambda p: None, on_close=lambda: None)
    app.update()
    dialog._done(profiles[0])
    check("设置页档案窗口点进入后关闭", _gone(dialog))
    modal = ProfileDialog(app, on_done=lambda p: None, on_close=lambda: None)
    app.update()
    style = ctypes.windll.user32.GetWindowLongW(ctypes.c_void_p(int(modal.winfo_id())), -16)
    check("弹出的档案窗口禁用了最小化按钮", not style & 0x00020000, hex(style))
    modal._cancel()
    check("档案窗口取消后关闭", _gone(modal))
    start = StartupChooser()
    start.update()
    style = ctypes.windll.user32.GetWindowLongW(ctypes.c_void_p(int(start.winfo_id())), -16)
    check("启动窗口保留最小化按钮", bool(style & 0x00020000), hex(style))
    start._release()
    for key in ("review", "practice", "question", "stats", "settings"):
        app.select(key)
        app.update_idletasks()
    app.update()
    app.destroy()
    print("[OK  ] 界面构造与切换")


def main():
    print("临时目录:", _TMP)
    test_bank()
    test_order_layout()
    sid, cid, ids = test_basic_data()
    test_grader(ids)
    test_scheduler(ids)
    test_records_and_stats(ids)
    test_import_export()
    test_profiles(ids)
    test_profile_lock()
    test_sql_injection()
    test_backup_and_switch()
    test_guards()
    test_review_plan(ids)
    if "--gui" in sys.argv:
        test_gui()
    db.close_conn()
    print("\n全部通过")


if __name__ == "__main__":
    try:
        main()
    finally:
        # 测试里改过数据路径，跑完必须还原，否则正式程序会指向临时目录
        try:
            config.set_user("db_path", _ORIG_DB)
        except Exception:
            pass
        shutil.rmtree(_TMP, ignore_errors=True)
