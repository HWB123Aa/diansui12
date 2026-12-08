import time
import tkinter as tk
from tkinter import messagebox, ttk

from .. import config, db, grader, scheduler, stats
from . import components, theme
from .widgets import BasePage, QuestionView, page_header

class QualityPicker(tk.Frame):
    OPTIONS = [(3, "熟练", theme.OK), (2, "熟悉", theme.ACCENT),
               (1, "初记", theme.WARN), (0, "生疏", theme.BAD)]

    def __init__(self, master, bg=theme.CARD):
        super().__init__(master, bg=bg)
        self.value = 2
        self._labels = {}
        for quality, text, color in self.OPTIONS:
            label = tk.Label(self, text=text, font=theme.FONT_SM, padx=12,
                             pady=5, cursor="hand2")
            label.pack(side="left", padx=3)
            label.bind("<Button-1>", lambda e, q=quality: self.set(q))
            self._labels[quality] = (label, color)

    def set(self, quality):
        self.value = quality
        self._paint()

    def _paint(self):
        for quality, (label, color) in self._labels.items():
            if quality == self.value:
                label.configure(bg=color, fg="#FFFFFF")
            else:
                label.configure(bg="#EEF2F9", fg=theme.MUTED)

class ReviewPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.queue = []
        self.index = 0
        self.correct = 0
        self.answered = 0
        self.skipped = 0
        self.started_at = 0.0
        self.current = None
        self.mode = "idle"
        self._reviewed = False
        self._last_ok = False
        self._pending_answer = ""
        self.picker = None
        self._build()

    def _build(self):
        head, right = page_header(self, "今日复习")
        head.pack(fill="x", padx=26, pady=(22, 14))

        self.subject_box = ttk.Combobox(right, state="readonly", width=14,
                                        font=theme.FONT_SM)
        self.subject_box.pack(side="left", padx=(0, 8))
        self.subject_box.bind("<<ComboboxSelected>>", lambda e: self._on_subject())

        self.start_btn = components.RoundButton(right, "开始复习", self.start,
                                                width=108, bg=theme.BG, height=34)
        self.start_btn.pack(side="left", padx=(4, 0))

        self.card = components.Card(self, pad=16, radius=18)
        self.card.pack(fill="both", expand=True, padx=26, pady=(0, 22))
        self.body = self.card.body

        self.view = QuestionView(self.body, on_submit=self.submit)

        self.footer = tk.Frame(self.body, bg=theme.CARD)
        self.progress = components.ProgressBar(self.footer, height=8, bg=theme.CARD)
        self.progress.pack(fill="x", padx=10, pady=(0, 10))

        line = tk.Frame(self.footer, bg=theme.CARD)
        line.pack(fill="x", padx=10, pady=(0, 10))
        self.counter = tk.Label(line, text="", bg=theme.CARD, fg=theme.MUTED,
                                font=theme.FONT_SM)
        self.counter.pack(side="left")
        self.action_box = tk.Frame(line, bg=theme.CARD)
        self.action_box.pack(side="right")

        self._show_idle()

    def refresh(self):
        self.reload()
        if self.mode == "idle":
            self._show_idle()

    def reset_for_profile(self):
        self.queue = []
        self.index = 0
        self.correct = 0
        self.answered = 0
        self.skipped = 0
        self.current = None
        self.mode = "idle"
        self._show_idle()

    def reload(self):
        names = ["全部科目"] + [s["name"] for s in db.list_subjects()]
        current = self.subject_box.get()
        self.subject_box["values"] = names
        self.subject_box.set(current if current in names else names[0])

    def _subject_id(self):
        return db.subject_id_of(self.subject_box.get())

    def _on_subject(self):
        if self.mode == "running" and self.queue:
            if not messagebox.askyesno("切换范围", "当前这一轮还没做完，切换会重新开始。继续？",
                                       parent=self):
                return
        self._show_idle()

    def _reset_body(self):
        for child in self.body.winfo_children():
            if child not in (self.view, self.footer):
                child.destroy()

    def _show_idle(self):
        self.mode = "idle"
        self.queue = []
        self.index = 0
        self.correct = 0
        self.answered = 0
        self.skipped = 0
        self.current = None
        self.view.pack_forget()
        self.footer.pack_forget()
        self._reset_body()

        plan = db.review_plan(self._subject_id())
        due = plan["available"]
        data = stats.overview()

        wrap = tk.Frame(self.body, bg=theme.CARD)
        wrap.pack(fill="both", expand=True)

        tk.Frame(wrap, bg=theme.CARD, height=1).pack(fill="both", expand=True)

        hero = tk.Frame(wrap, bg=theme.CARD)
        hero.pack(fill="x", padx=6, pady=(10, 0))

        canvas = tk.Canvas(hero, width=64, height=64, bg=theme.CARD,
                           highlightthickness=0)
        canvas.pack(side="left", padx=(0, 16))
        canvas.create_oval(2, 2, 62, 62, fill=theme.ACCENT_SOFT, outline="")
        canvas.create_oval(16, 16, 48, 48, fill=theme.ACCENT, outline="")
        canvas.create_line(24, 32, 30, 38, 41, 26, fill="#FFFFFF", width=3,
                           capstyle="round", joinstyle="round")

        hero_text = tk.Frame(hero, bg=theme.CARD)
        hero_text.pack(side="left", fill="x", expand=True)
        title = tk.Frame(hero_text, bg=theme.CARD)
        title.pack(fill="x")
        tk.Label(title, text=str(due), bg=theme.CARD, fg=theme.ACCENT,
                 font=theme.FONT_BIG).pack(side="left")
        tk.Label(title, text="道题排到了今天", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_H2).pack(side="left", padx=(8, 0), pady=(10, 0))

        note = ""
        if plan["due"] > due:
            if due == 0:
                note = "今天上限 {} 题已经做完，还有 {} 道留到以后".format(
                    plan["limit"], plan["due"])
            else:
                note = "今天上限 {} 题，另有 {} 道排在后面".format(
                    plan["limit"], plan["due"] - due)
        elif plan["done"]:
            note = "今天已复习 {} 题，上限 {}".format(plan["done"], plan["limit"])
        if note:
            tk.Label(hero_text, text=note, bg=theme.CARD, fg=theme.MUTED,
                     font=theme.FONT_SM, anchor="w").pack(fill="x", pady=(2, 0))

        tiles = tk.Frame(wrap, bg=theme.CARD)
        tiles.pack(fill="x", padx=6, pady=18)
        for i in range(3):
            tiles.columnconfigure(i, weight=1, uniform="tile")
        today_total = data["today_answered"]
        today_ok = data["today_correct"]
        today_rate = (today_ok * 100.0 / today_total) if today_total else 0.0
        items = [
            ("今天已做", "{} 题".format(today_total), "其中答对 {} 题".format(today_ok)),
            ("今天正确率", "{:.0f}%".format(today_rate), "基于今天的作答"),
            ("题库总量", "{} 题".format(data["total"]), "累计作答 {} 次".format(data["answered"])),
        ]
        for i, (label, value, note) in enumerate(items):
            tile = tk.Frame(tiles, bg="#F7FAFF")
            tile.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            tk.Label(tile, text=label, bg="#F7FAFF", fg=theme.MUTED,
                     font=theme.FONT_TINY, anchor="w").pack(fill="x", padx=14, pady=(10, 0))
            tk.Label(tile, text=value, bg="#F7FAFF", fg=theme.TEXT,
                     font=("Microsoft YaHei UI", 16, "bold"), anchor="w").pack(
                fill="x", padx=14)
            tk.Label(tile, text=note, bg="#F7FAFF", fg="#93A2B7",
                     font=theme.FONT_TINY, anchor="w").pack(fill="x", padx=14, pady=(0, 10))

        btns = tk.Frame(wrap, bg=theme.CARD)
        btns.pack(pady=(2, 0))
        components.RoundButton(btns, "开始复习", self.start, width=140,
                               height=42, bg=theme.CARD).pack(side="left", padx=4)
        components.RoundButton(btns, "去自由练习", lambda: self.app.select("practice"),
                               kind="ghost", width=120, height=42,
                               bg=theme.CARD).pack(side="left", padx=4)

        tk.Frame(wrap, bg=theme.CARD, height=1).pack(fill="both", expand=True)

    def start(self):
        if self.mode == "running" and self.queue:
            if not messagebox.askyesno(
                    "重新开始",
                    "当前这一轮还没结束，重新开始会丢掉这道题的选择。继续？",
                    parent=self):
                return
        plan = db.review_plan(self._subject_id())
        self.queue = db.due_questions(limit=plan["available"],
                                     subject_id=self._subject_id())
        if not self.queue:
            self._show_idle()
            if plan["due"] > 0:
                messagebox.showinfo(
                    "今天的复习已经做满",
                    "每日上限 {} 题，今天已经复习了 {} 题。\n"
                    "剩下的 {} 道到期题会留到下次，想继续练可以去自由练习。".format(
                        plan["limit"], plan["done"], plan["due"]),
                    parent=self)
            else:
                messagebox.showinfo("今天没有待复习的题",
                                    "这个范围里的题都已经安排到以后了。\n可以去自由练习，或者等明天再来。",
                                    parent=self)
            return
        self.index = 0
        self.correct = 0
        self.answered = 0
        self.skipped = 0
        self.current = self.queue[0]
        self.mode = "running"
        self._show_question()

    def _show_question(self):
        self._reset_body()
        self.footer.pack(fill="x", side="bottom")
        self.view.pack(fill="both", expand=True)
        self.view.load(self.current)
        self.view.focus_answer()
        self.started_at = time.time()
        self._reviewed = False
        self._last_ok = False
        self._pending_answer = ""
        self._render_actions("answering")
        self._update_progress()

    def _update_progress(self):
        total = len(self.queue)
        done = self.index
        self.progress.set((done + 1) / total if total else 0)
        self.counter.configure(text="第 {} / {} 题".format(min(done + 1, total), total))

    def _render_actions(self, mode):
        for child in self.action_box.winfo_children():
            child.destroy()
        self.picker = None
        components.RoundButton(self.action_box, "结束练习", self.end_session,
                               kind="ghost", width=88, bg=theme.CARD,
                               height=36).pack(side="left", padx=(0, 8))
        if mode == "answering":
            components.RoundButton(self.action_box, "跳过", self.skip, kind="ghost",
                                   width=72, bg=theme.CARD, height=36).pack(side="right", padx=(0, 8))
            components.RoundButton(self.action_box, "提交答案", self.submit,
                                   width=108, bg=theme.CARD, height=36).pack(side="right")
        elif mode == "self":
            components.RoundButton(self.action_box, "答错了", lambda: self._manual(False),
                                   kind="ghost", width=78, bg=theme.CARD,
                                   height=36).pack(side="right", padx=(0, 6))
            components.RoundButton(self.action_box, "答对了", lambda: self._manual(True),
                                   kind="success", width=78, bg=theme.CARD,
                                   height=36).pack(side="right")
        else:
            self.picker = QualityPicker(self.action_box, bg=theme.CARD)
            self.picker.pack(side="left", padx=(0, 12))
            self.picker.set(2)
            components.RoundButton(self.action_box, "下一题", self.next_question,
                                   width=100, bg=theme.CARD, height=36).pack(side="right")

    def submit(self):
        if not self.current:
            return
        answer = self.view.get_answer()
        if not answer.strip():
            messagebox.showinfo("还没作答", "先选一个答案或写下内容，再提交。", parent=self)
            return

        qtype = self.current.get("qtype")
        if qtype in config.MANUAL_TYPES:
            self.view.reveal(None, grader.answer_display(self.current),
                             self.current.get("analysis") or "")
            self._pending_answer = answer
            self._render_actions("self")
            return

        ok = grader.grade(self.current, answer)
        cost = int((time.time() - self.started_at) * 1000)
        db.record_answer(self.current["id"], answer, ok, cost, "review")
        self._last_ok = ok
        self.answered += 1
        if ok:
            self.correct += 1
        self.view.reveal(ok, grader.answer_display(self.current),
                         self.current.get("analysis") or "")
        self._finish_actions(ok)

    def _manual(self, ok):
        cost = int((time.time() - self.started_at) * 1000)
        db.record_answer(self.current["id"], self._pending_answer, ok, cost, "review")
        self._last_ok = ok
        self.answered += 1
        if ok:
            self.correct += 1
        self.view.mark_self(ok)
        self._finish_actions(ok)

    def _finish_actions(self, ok):
        self._reviewed = True
        self._render_actions("done")

        self.picker.set(3 if ok else 1)

    def _save_review_state(self):
        if not self.current:
            return
        if self.picker is not None and self.picker.winfo_exists():
            quality = self.picker.value
        else:
            quality = 2 if self._last_ok else 1
        state = db.get_review_state(self.current["id"]) or {}
        db.save_review_state(self.current["id"],
                             scheduler.next_state(state, quality))
        self.app._update_due()

    def next_question(self):
        if not self.current:
            return
        self._save_review_state()
        self._advance()

    def end_session(self):
        if self.mode == "idle" or not self.current:
            return
        if not messagebox.askyesno(
                "结束练习",
                "现在结束会保留已经答过的题，当前这道还没提交的答案不会记录。确定结束？",
                parent=self):
            return
        if self._reviewed:
            self._save_review_state()
        self._show_idle()

    def skip(self):
        if not self.current:
            return

        state = db.get_review_state(self.current["id"]) or {}
        db.save_review_state(self.current["id"], scheduler.next_state(state, 1))
        self.skipped += 1
        self.app._update_due()
        self._advance()

    def _advance(self):
        self.index += 1
        if self.index >= len(self.queue):
            self._show_done()
            return
        self.current = self.queue[self.index]
        self._show_question()

    def _show_done(self):
        self.mode = "done"
        self.view.pack_forget()
        self.footer.pack_forget()
        self._reset_body()

        total = len(self.queue)
        answered = self.answered
        rate = self.correct / answered if answered else 0

        wrap = tk.Frame(self.body, bg=theme.CARD)
        wrap.pack(fill="both", expand=True)
        center = tk.Frame(wrap, bg=theme.CARD)
        center.pack(expand=True)

        ring = components.Ring(center, size=150, thickness=14, bg=theme.CARD,
                               color=theme.OK if rate >= 0.6 else theme.WARN)
        ring.pack(pady=(0, 10))
        ring.set(rate, label="{:.0f}%".format(rate * 100), sub="本轮正确率")

        tk.Label(center, text="这一轮做完了", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_H2).pack(pady=(6, 4))
        note = "共 {} 题，答对 {} 题".format(total, self.correct)
        if self.skipped:
            note += "，跳过 {} 题排到了明天".format(self.skipped)
        tk.Label(center, text=note,
                 bg=theme.CARD, fg=theme.MUTED, font=theme.FONT_SM).pack()

        btns = tk.Frame(center, bg=theme.CARD)
        btns.pack(pady=18)
        components.RoundButton(btns, "再复习一轮", self.start, width=120,
                               bg=theme.CARD, height=38).pack(side="left", padx=5)
        components.RoundButton(btns, "去学习统计", lambda: self.app.select("stats"),
                               kind="ghost", width=110, bg=theme.CARD,
                               height=38).pack(side="left", padx=5)
