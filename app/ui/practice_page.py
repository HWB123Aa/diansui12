import random
import time
import tkinter as tk
from tkinter import messagebox, ttk

from .. import config, db, grader, stats
from . import components, theme
from .widgets import BasePage, QuestionView, page_header

TYPE_RANDOM = "随机混合"
TYPE_LABELS = [TYPE_RANDOM] + [config.QTYPE_LABEL[key] for key in config.QTYPE_ORDER]
SIZES = ["10", "20", "30", "50", "100", "200", "全部"]

def _interleave_by_type(items):

    buckets = {}
    for item in items:
        buckets.setdefault(item.get("qtype"), []).append(item)
    for bucket in buckets.values():
        random.shuffle(bucket)
    keys = list(buckets)
    random.shuffle(keys)
    mixed = []
    while keys:
        for key in list(keys):
            bucket = buckets[key]
            if bucket:
                mixed.append(bucket.pop())
            if not bucket:
                keys.remove(key)
    return mixed

class PracticePage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.queue = []
        self.index = 0
        self.correct = 0
        self.done = 0
        self.current = None
        self.started_at = 0.0
        self._pending = ""
        self._build()

    def _build(self):
        head, _ = page_header(self, "自由练习")
        head.pack(fill="x", padx=26, pady=(22, 12))

        bar = components.Card(self, pad=14, radius=14)
        bar.pack(fill="x", padx=26, pady=(0, 14))
        row = bar.body

        def tag(text):
            tk.Label(row, text=text, bg=theme.CARD, fg=theme.MUTED,
                     font=theme.FONT_SM).pack(side="left", padx=(0, 6))

        tag("科目")
        self.subject_box = ttk.Combobox(row, state="readonly", width=11,
                                        font=theme.FONT_SM)
        self.subject_box.pack(side="left", padx=(0, 12))

        tag("题型")
        self.qtype_box = ttk.Combobox(row, state="readonly", width=9,
                                      font=theme.FONT_SM, values=TYPE_LABELS)
        self.qtype_box.set(TYPE_RANDOM)
        self.qtype_box.pack(side="left", padx=(0, 12))

        tag("题量")
        self.count_box = ttk.Combobox(row, state="readonly", width=6,
                                      font=theme.FONT_SM, values=SIZES)
        self.count_box.set("20")
        self.count_box.pack(side="left", padx=(0, 12))

        tag("顺序")
        self.order_box = ttk.Combobox(row, state="readonly", width=8,
                                      font=theme.FONT_SM,
                                      values=["随机交叉", "按顺序"])
        self.order_box.set("随机交叉")
        self.order_box.pack(side="left", padx=(0, 12))

        self.only_wrong = tk.BooleanVar(value=False)
        tk.Checkbutton(row, text="只练做错过的", variable=self.only_wrong,
                       bg=theme.CARD, fg=theme.TEXT_SOFT, font=theme.FONT_SM,
                       activebackground=theme.CARD, activeforeground=theme.TEXT,
                       selectcolor=theme.ACCENT_SOFT, bd=0,
                       highlightthickness=0).pack(side="left")

        components.RoundButton(row, "开始练习", self.start, width=100,
                               height=34, bg=theme.CARD).pack(side="right")

        self.card = components.Card(self, pad=16, radius=18)
        self.card.pack(fill="both", expand=True, padx=26, pady=(0, 22))
        self.body = self.card.body

        self.view = QuestionView(self.body, on_change=None, on_submit=self.submit)

        self.footer = tk.Frame(self.body, bg=theme.CARD)
        line = tk.Frame(self.footer, bg=theme.CARD)
        line.pack(fill="x", padx=10, pady=(10, 2))
        self.counter = tk.Label(line, text="", bg=theme.CARD, fg=theme.MUTED,
                                font=theme.FONT_SM)
        self.counter.pack(side="left")
        self.actions = tk.Frame(line, bg=theme.CARD)
        self.actions.pack(side="right")

        self._show_idle()

    def refresh(self):
        names = ["全部科目"] + [s["name"] for s in db.list_subjects()]
        current = self.subject_box.get()
        self.subject_box["values"] = names
        self.subject_box.set(current if current in names else names[0])

    def reset_for_profile(self):
        self.queue = []
        self.index = 0
        self.correct = 0
        self.done = 0
        self.current = None
        self._show_idle()

    def _qtype_key(self):
        label = self.qtype_box.get()
        if not label or label == TYPE_RANDOM:
            return None
        return config.QTYPE_BY_LABEL.get(label)

    def _subject_id(self):
        return db.subject_id_of(self.subject_box.get())

    def _clear_body(self):
        for child in self.body.winfo_children():
            if child not in (self.view, self.footer):
                child.destroy()

    def _show_idle(self):
        self.queue = []
        self.index = 0
        self.correct = 0
        self.done = 0
        self.current = None
        self.view.pack_forget()
        self.footer.pack_forget()
        self._clear_body()

        wrap = tk.Frame(self.body, bg=theme.CARD)
        wrap.pack(fill="both", expand=True, padx=6)

        head = tk.Frame(wrap, bg=theme.CARD)
        head.pack(fill="x", pady=(8, 4))
        tk.Label(head, text="选一个专题开始", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_H2).pack(side="left")

        holder = tk.Frame(wrap, bg=theme.CARD)
        holder.pack(fill="both", expand=True, pady=(10, 0))
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)
        canvas = tk.Canvas(holder, bg=theme.CARD, highlightthickness=0, bd=0)
        scroll = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        grid = tk.Frame(canvas, bg=theme.CARD)
        window = canvas.create_window((0, 0), window=grid, anchor="nw")

        def sync_scroll(_event=None):
            if grid.winfo_reqheight() > canvas.winfo_height():
                scroll.grid()
            else:
                scroll.grid_remove()

        grid.bind("<Configure>", lambda e: (
            canvas.configure(scrollregion=canvas.bbox("all")), sync_scroll()))
        canvas.bind("<Configure>", lambda e: (
            canvas.itemconfigure(window, width=e.width), sync_scroll()))
        canvas.bind("<MouseWheel>", lambda e: canvas.yview_scroll(
            int(-e.delta / 120), "units"))

        for i in range(3):
            grid.columnconfigure(i, weight=1, uniform="sub")

        subjects = stats.subject_summary()
        for i, item in enumerate(subjects):
            tile = tk.Frame(grid, bg="#F7FAFF", cursor="hand2",
                            highlightthickness=1, highlightbackground="#EAF0F8")
            tile.grid(row=i // 3, column=i % 3, sticky="nsew",
                      padx=(0 if i % 3 == 0 else 8, 0), pady=(0, 8))

            name = tk.Label(tile, text=item["subject"], bg="#F7FAFF",
                            fg=theme.TEXT, font=theme.FONT_BOLD, anchor="w")
            name.pack(fill="x", padx=14, pady=(10, 0))
            total = item.get("total") or 0
            answered = item.get("answered") or 0
            info = tk.Label(tile, text="{} 题 · 已练 {} · 正确率 {:.0f}%".format(
                total, answered, item.get("rate") or 0),
                bg="#F7FAFF", fg=theme.MUTED, font=theme.FONT_TINY, anchor="w")
            info.pack(fill="x", padx=14)

            bar = components.ProgressBar(tile, height=5, bg="#F7FAFF",
                                         color=theme.ACCENT)
            bar.pack(fill="x", padx=14, pady=(6, 10))
            bar.set(answered / total if total else 0, animate_it=False)

            for widget in (tile, name, info, bar):
                widget.bind("<Button-1>",
                            lambda e, s=item["subject"]: self.quick_start(s))

        if not subjects:
            tk.Label(grid, text="题库还是空的，先去“题库管理”加几道题",
                     bg=theme.CARD, fg=theme.MUTED,
                     font=theme.FONT_SM).grid(row=0, column=0, columnspan=3, pady=30)

        bottom = tk.Frame(wrap, bg=theme.CARD)
        bottom.pack(fill="x", pady=(6, 8))
        components.RoundButton(bottom, "随机来一组", self.quick_random,
                               width=110, height=36,
                               bg=theme.CARD).pack(side="right")

    def quick_start(self, subject):
        self.subject_box.set(subject)
        self.only_wrong.set(False)
        self.start()

    def quick_random(self):
        self.subject_box.set("全部科目")
        self.qtype_box.set(TYPE_RANDOM)
        self.only_wrong.set(False)
        self.start()

    def start(self):
        if self.current and self.queue:
            if not messagebox.askyesno(
                    "重新开始",
                    "当前这一组还没结束，重新开始会丢掉这道题的选择。继续？",
                    parent=self):
                return
        subject_id = self._subject_id()
        qtype = self._qtype_key()
        only_wrong = self.only_wrong.get()
        items = db.list_questions(subject_id=subject_id, qtype=qtype,
                                 with_stats=only_wrong)
        if only_wrong:
            items = [q for q in items if q.get("done_times") and (q.get("accuracy") or 0) < 60]
        if not items:
            if qtype:
                messagebox.showinfo("这个题型还没有题",
                                    "换一个题型，或者切到“随机混合”试试。", parent=self)
            else:
                messagebox.showinfo("这里还没有题",
                                    "换个科目试试，或者先去“题库管理”加几道题。", parent=self)
            return

        order = self.order_box.get()
        if order == "按顺序":
            items.reverse()
        else:
            random.shuffle(items)
            if qtype is None:
                items = _interleave_by_type(items)

        raw = self.count_box.get()
        limit = len(items) if raw == "全部" else min(int(raw), len(items))
        self.queue = items[:limit]
        self.index = 0
        self.correct = 0
        self.done = 0
        self.current = self.queue[0]
        self._show_question()

    def _show_question(self):
        self._clear_body()
        self.footer.pack(fill="x", side="bottom")
        self.view.pack(fill="both", expand=True)
        self.view.load(self.current)
        self.view.focus_answer()
        self.started_at = time.time()
        self._render_actions("answering")
        self._update_counter()

    def _update_counter(self):
        total = len(self.queue)
        rate = "正确率 {:.0f}%".format(self.correct / self.done * 100) if self.done else "还没有作答"
        self.counter.configure(text="第 {} / {} 题 · {}".format(
            min(self.index + 1, total), total, rate))

    def _render_actions(self, mode):
        for child in self.actions.winfo_children():
            child.destroy()
        components.RoundButton(self.actions, "结束练习", self.end_session,
                               kind="ghost", width=88, bg=theme.CARD,
                               height=34).pack(side="left", padx=(0, 8))
        if mode == "answering":
            components.RoundButton(self.actions, "看答案", self.show_answer,
                                   kind="ghost", width=84, bg=theme.CARD,
                                   height=34).pack(side="right", padx=(0, 8))
            components.RoundButton(self.actions, "提交答案", self.submit,
                                   width=104, bg=theme.CARD,
                                   height=34).pack(side="right")
        elif mode == "self":
            components.RoundButton(self.actions, "答错了", lambda: self._manual(False),
                                   kind="ghost", width=76, bg=theme.CARD,
                                   height=34).pack(side="right", padx=(0, 6))
            components.RoundButton(self.actions, "答对了", lambda: self._manual(True),
                                   kind="success", width=76, bg=theme.CARD,
                                   height=34).pack(side="right")
        else:
            components.RoundButton(self.actions, "下一题", self.next_question,
                                   width=100, bg=theme.CARD,
                                   height=34).pack(side="right")

    def submit(self):
        if not self.current:
            return
        answer = self.view.get_answer()
        if not answer.strip():
            messagebox.showinfo("还没作答", "先选一个答案或者写下内容。", parent=self)
            return
        qtype = self.current.get("qtype")
        if qtype in config.MANUAL_TYPES:
            self.view.reveal(None, grader.answer_display(self.current),
                             self.current.get("analysis") or "")
            self._pending = answer
            self._render_actions("self")
            return
        ok = grader.grade(self.current, answer)
        db.record_answer(self.current["id"], answer, ok,
                         int((time.time() - self.started_at) * 1000))
        self.done += 1
        if ok:
            self.correct += 1
        self.view.reveal(ok, grader.answer_display(self.current),
                         self.current.get("analysis") or "")
        self._render_actions("done")
        self._update_counter()

    def _manual(self, ok):
        answer = self._pending
        db.record_answer(self.current["id"], answer, ok,
                         int((time.time() - self.started_at) * 1000))
        self.done += 1
        if ok:
            self.correct += 1
        self.view.mark_self(ok)
        self._render_actions("done")
        self._update_counter()

    def show_answer(self):
        if not self.current:
            return
        self.view.reveal(None, grader.answer_display(self.current),
                         self.current.get("analysis") or "")
        self._render_actions("done")
        self._update_counter()

    def next_question(self):
        self.index += 1
        if self.index >= len(self.queue):
            total = len(self.queue)
            rate = self.correct / self.done * 100 if self.done else 0
            messagebox.showinfo("这一组刷完了",
                                "共 {} 题，作答 {} 题，答对 {} 题，正确率 {:.0f}%。".format(
                                    total, self.done, self.correct, rate), parent=self)
            self._show_idle()
            return
        self.current = self.queue[self.index]
        self._show_question()

    def end_session(self):
        if not self.current:
            return
        if not messagebox.askyesno(
                "结束练习",
                "现在结束会保留已经答过的题，当前这道还没提交的答案不会记录。确定结束？",
                parent=self):
            return
        self._show_idle()
