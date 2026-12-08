import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .. import config, db, importer
from . import components, theme
from .widgets import BasePage, page_header
from .winfix import lock_modal

TYPE_CHOICES = [config.QTYPE_LABEL[k] for k in config.QTYPE_ORDER]

class PlaceholderEntry(tk.Entry):
    def __init__(self, master, placeholder, **kwargs):
        kwargs.setdefault("font", theme.FONT)
        kwargs.setdefault("relief", "flat")
        kwargs.setdefault("bg", "#F5F8FC")
        kwargs.setdefault("fg", theme.TEXT)
        kwargs.setdefault("highlightthickness", 1)
        kwargs.setdefault("highlightbackground", theme.BORDER)
        kwargs.setdefault("highlightcolor", theme.ACCENT)
        super().__init__(master, **kwargs)
        self.placeholder = placeholder
        self._showing = False
        self.bind("<FocusIn>", self._on_in)
        self.bind("<FocusOut>", self._on_out)
        self._show_placeholder()

    def _show_placeholder(self):
        if not self.get():
            self._showing = True
            self.insert(0, self.placeholder)
            self.configure(fg="#9AA8BC")

    def _on_in(self, _event):
        if self._showing:
            self.delete(0, "end")
            self.configure(fg=theme.TEXT)
            self._showing = False

    def _on_out(self, _event):
        if not self.get():
            self._show_placeholder()

    def value(self):
        return "" if self._showing else self.get().strip()

    def clear(self):
        self.delete(0, "end")
        self._on_out(None)

class QuestionEditor(tk.Toplevel):
    def __init__(self, master, question=None, on_saved=None):
        super().__init__(master)
        self.question = question
        self.on_saved = on_saved
        self.title("编辑题目" if question else "新增题目")
        self.configure(bg=theme.BG)
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        self.grab_set()
        lock_modal(self)

        width, height = 760, 700
        self.geometry("{}x{}".format(width, height))
        self.update_idletasks()
        root = master.winfo_toplevel()
        x = root.winfo_rootx() + (root.winfo_width() - width) // 2
        y = root.winfo_rooty() + max(20, (root.winfo_height() - height) // 2)
        self.geometry("+{}+{}".format(max(0, x), max(0, y)))

        shell = tk.Frame(self, bg=theme.BG)
        shell.pack(fill="both", expand=True, padx=18, pady=16)

        card = components.Card(shell, pad=16, radius=16)
        card.pack(fill="both", expand=True)
        body = card.body

        top = tk.Frame(body, bg=theme.CARD)
        top.pack(fill="x")
        self.type_box = ttk.Combobox(top, state="readonly", width=10,
                                     values=TYPE_CHOICES, font=theme.FONT_SM)
        self.type_box.pack(side="left")
        self.type_box.bind("<<ComboboxSelected>>", lambda e: self._render_fields())

        tk.Label(top, text="科目", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM).pack(side="left", padx=(16, 4))
        self.subject_box = ttk.Combobox(top, width=14, font=theme.FONT_SM,
                                        values=[s["name"] for s in db.list_subjects()])
        self.subject_box.pack(side="left")
        self.subject_box.bind("<<ComboboxSelected>>",
                              lambda e: self._sync_chapters())

        tk.Label(top, text="章节", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM).pack(side="left", padx=(14, 4))
        self.chapter_box = ttk.Combobox(top, width=14, font=theme.FONT_SM)
        self.chapter_box.pack(side="left")

        tk.Label(body, text="题干", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM, anchor="w").pack(fill="x", pady=(14, 4))
        self.stem_text = tk.Text(body, height=4, font=theme.FONT, wrap="word",
                                  relief="flat", bg="#F5F8FC",
                                  highlightthickness=1,
                                  highlightbackground=theme.BORDER,
                                  highlightcolor=theme.ACCENT, padx=10, pady=8)
        self.stem_text.pack(fill="x")

        self.fields = tk.Frame(body, bg=theme.CARD)
        self.fields.pack(fill="both", expand=True, pady=(8, 0))

        tk.Label(body, text="解析", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM, anchor="w").pack(fill="x", pady=(8, 4))
        self.analysis_text = tk.Text(body, height=3, font=theme.FONT, wrap="word",
                                      relief="flat", bg="#F5F8FC",
                                      highlightthickness=1,
                                      highlightbackground=theme.BORDER,
                                      highlightcolor=theme.ACCENT, padx=10, pady=6)
        self.analysis_text.pack(fill="x")

        tags_row = tk.Frame(body, bg=theme.CARD)
        tags_row.pack(fill="x", pady=(8, 0))
        tk.Label(tags_row, text="标签", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM).pack(side="left")
        self.tags_entry = tk.Entry(tags_row, font=theme.FONT, relief="flat",
                                   bg="#F5F8FC", highlightthickness=1,
                                   highlightbackground=theme.BORDER,
                                   highlightcolor=theme.ACCENT)
        self.tags_entry.pack(side="left", fill="x", expand=True, padx=(8, 0), ipady=5)

        footer = tk.Frame(body, bg=theme.CARD)
        footer.pack(fill="x", pady=(14, 0))
        components.RoundButton(footer, "取消", self.destroy, kind="ghost",
                               width=84, height=36, bg=theme.CARD).pack(side="right", padx=(8, 0))
        components.RoundButton(footer, "保存题目", self.save, width=104,
                               height=36, bg=theme.CARD).pack(side="right")

        self._option_entries = []
        self._answer_entry = None
        self._answer_text = None
        self._judge_box = None

        self._fill(question)

    def _fill(self, question):
        q = question or {}
        label = config.QTYPE_LABEL.get(q.get("qtype") or "single", "单选题")
        self.type_box.set(label)
        self.subject_box.set(q.get("subject_name") or
                             (db.list_subjects()[0]["name"] if db.list_subjects() else ""))
        self._sync_chapters(q.get("chapter_name"))
        self.stem_text.insert("1.0", q.get("stem") or "")
        self.analysis_text.insert("1.0", q.get("analysis") or "")
        self.tags_entry.insert(0, q.get("tags") or "")
        self._answer_value = q.get("answer") or ""
        self._options_value = list(q.get("options") or [])
        self._render_fields()

    def _sync_chapters(self, selected=None):
        subject_id = db.subject_id_of(self.subject_box.get().strip())
        names = [c["name"] for c in db.list_chapters(subject_id)] if subject_id else []
        self.chapter_box["values"] = names
        if selected:
            self.chapter_box.set(selected)
        elif names:
            self.chapter_box.set(names[0])
        else:
            self.chapter_box.set("")

    def _render_fields(self):
        for child in self.fields.winfo_children():
            child.destroy()
        self._option_entries = []
        self._answer_entry = None
        self._answer_text = None
        self._judge_box = None

        qtype = config.QTYPE_BY_LABEL.get(self.type_box.get(), "single")
        self._qtype = qtype

        if qtype in ("single", "multiple", "order"):
            for i in range(max(4, len(self._options_value))):
                row = tk.Frame(self.fields, bg=theme.CARD)
                row.pack(fill="x", pady=3)
                letter = chr(ord("A") + i)
                tk.Label(row, text=letter, bg=theme.CARD, fg=theme.ACCENT,
                         font=theme.FONT_BOLD, width=2).pack(side="left")
                entry = tk.Entry(row, font=theme.FONT, relief="flat",
                                 bg="#F5F8FC", highlightthickness=1,
                                 highlightbackground=theme.BORDER,
                                 highlightcolor=theme.ACCENT)
                entry.pack(side="left", fill="x", expand=True, ipady=5)
                if i < len(self._options_value):
                    entry.insert(0, self._options_value[i])
                self._option_entries.append(entry)

        answer_row = tk.Frame(self.fields, bg=theme.CARD)
        answer_row.pack(fill="x", pady=(4, 0))
        tk.Label(answer_row, text="答案", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM).pack(side="left")

        if qtype == "judge":
            self._judge_box = ttk.Combobox(answer_row, state="readonly", width=8,
                                           values=["对", "错"], font=theme.FONT_SM)
            self._judge_box.set(self._answer_value if self._answer_value in ("对", "错") else "对")
            self._judge_box.pack(side="left", padx=8)
        elif qtype in ("short", "calc"):
            self._answer_text = tk.Text(self.fields, height=4, font=theme.FONT,
                                         wrap="word", relief="flat", bg="#F5F8FC",
                                         highlightthickness=1,
                                         highlightbackground=theme.BORDER,
                                         highlightcolor=theme.ACCENT, padx=8, pady=6)
            self._answer_text.insert("1.0", self._answer_value)
            self._answer_text.pack(fill="x", pady=(4, 0))
        else:
            self._answer_entry = tk.Entry(answer_row, font=theme.FONT, width=28,
                                          relief="flat", bg="#F5F8FC",
                                          highlightthickness=1,
                                          highlightbackground=theme.BORDER,
                                          highlightcolor=theme.ACCENT)
            self._answer_entry.pack(side="left", padx=8, ipady=5)
            self._answer_entry.insert(0, self._answer_value)

    def save(self):
        stem = self.stem_text.get("1.0", "end").strip()
        if not stem:
            messagebox.showwarning("还差题干", "题干不能空着。", parent=self)
            return
        subject = self.subject_box.get().strip()
        if not subject:
            messagebox.showwarning("还没选科目", "选一个科目，或者直接在框里输入新科目名。", parent=self)
            return
        chapter = self.chapter_box.get().strip()

        qtype = self._qtype
        options = []
        if qtype in ("single", "multiple", "order"):
            options = [e.get().strip() for e in self._option_entries]
            options = [o for o in options if o]
            if len(options) < 2:
                messagebox.showwarning("选项太少", "至少写两个选项。", parent=self)
                return

        if qtype == "judge":
            answer = self._judge_box.get()
        elif qtype in ("short", "calc"):
            answer = self._answer_text.get("1.0", "end").strip()
        else:
            answer = self._answer_entry.get().strip()
            if qtype != "blank":
                answer = answer.upper()

        if not answer:
            messagebox.showwarning("还差答案", "答案不能空着。", parent=self)
            return

        subject_id = db.subject_id_of(subject)
        if subject_id is None:
            subject_id = db.add_subject(subject)

        chapter_id = None
        if chapter:
            for item in db.list_chapters(subject_id):
                if item["name"] == chapter:
                    chapter_id = item["id"]
                    break
            if chapter_id is None:
                chapter_id = db.add_chapter(subject_id, chapter)

        data = {
            "subject_id": subject_id,
            "chapter_id": chapter_id,
            "qtype": qtype,
            "stem": stem,
            "options": options,
            "answer": answer,
            "analysis": self.analysis_text.get("1.0", "end").strip(),
            "tags": self.tags_entry.get().strip(),
        }
        try:
            if self.question:
                db.update_question(self.question["id"], data)
            else:
                db.add_question(data)
        except Exception as exc:
            messagebox.showwarning("保存失败", str(exc), parent=self)
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()

class QuestionPage(BasePage):
    PAGE_SIZE = 100

    def __init__(self, master, app):
        super().__init__(master, app)
        self._search_job = None
        self.page = 0
        self._build()

    def _build(self):
        head, right = page_header(self, "题库管理")
        head.pack(fill="x", padx=26, pady=(22, 12))

        components.RoundButton(right, "新增题目", self.add_question, width=104,
                               height=34, bg=theme.BG).pack(side="left")

        bar = components.Card(self, pad=12, radius=14)
        bar.pack(fill="x", padx=26, pady=(0, 12))
        row = bar.body

        self.search = PlaceholderEntry(row, "搜索题干、解析或标签", width=28)
        self.search.pack(side="left", fill="x", expand=True, ipady=6)
        self.search.bind("<KeyRelease>", self._on_search)
        self.search.bind("<Return>", lambda e: self.refresh())

        self.subject_box = ttk.Combobox(row, state="readonly", width=13,
                                        font=theme.FONT_SM)
        self.subject_box.pack(side="left", padx=(10, 0))
        self.subject_box.bind("<<ComboboxSelected>>", lambda e: self._filter_changed())

        self.type_box = ttk.Combobox(row, state="readonly", width=9,
                                     font=theme.FONT_SM,
                                     values=["全部题型"] + TYPE_CHOICES)
        self.type_box.set("全部题型")
        self.type_box.pack(side="left", padx=(8, 0))
        self.type_box.bind("<<ComboboxSelected>>", lambda e: self._filter_changed())

        components.RoundButton(row, "重置", self.reset_filters, kind="ghost",
                               width=64, height=32, bg=theme.CARD).pack(side="left", padx=(8, 0))
        components.RoundButton(row, "导入", self.import_csv, kind="ghost",
                               width=64, height=32, bg=theme.CARD).pack(side="left", padx=(8, 0))
        components.RoundButton(row, "导出", self.export_csv, kind="ghost",
                               width=64, height=32, bg=theme.CARD).pack(side="left", padx=(6, 0))
        components.RoundButton(row, "模板", self.save_template, kind="ghost",
                               width=64, height=32, bg=theme.CARD).pack(side="left", padx=(6, 0))

        bottom = tk.Frame(self, bg=theme.BG)
        bottom.pack(side="bottom", fill="x", padx=26, pady=(0, 18))
        self.status = tk.Label(bottom, text="", bg=theme.BG, fg=theme.MUTED,
                               font=theme.FONT_SM)
        self.status.pack(side="left")

        components.RoundButton(bottom, "上一页", self.prev_page, kind="ghost",
                               width=64, height=30, bg=theme.BG).pack(
                                   side="left", padx=(12, 4))
        self.page_label = tk.Label(bottom, text="", bg=theme.BG, fg=theme.TEXT_SOFT,
                                   font=theme.FONT_SM)
        self.page_label.pack(side="left")
        components.RoundButton(bottom, "下一页", self.next_page, kind="ghost",
                               width=64, height=30, bg=theme.BG).pack(
                                   side="left", padx=(4, 0))

        components.RoundButton(bottom, "删除", self.delete_question, kind="danger",
                               width=72, height=32, bg=theme.BG).pack(side="right", padx=(8, 0))
        components.RoundButton(bottom, "编辑", self.edit_question, kind="ghost",
                               width=72, height=32, bg=theme.BG).pack(side="right")
        self.empty_hint = tk.Label(bottom, text="", bg=theme.BG, fg="#9AA8BC",
                                   font=theme.FONT_SM)
        self.empty_hint.pack(side="right", padx=(0, 16))

        table_card = components.Card(self, pad=10, radius=16)
        table_card.pack(fill="both", expand=True, padx=26, pady=(0, 12))
        holder = table_card.body

        columns = ("stem", "qtype", "subject", "chapter", "done", "rate", "next")
        self.tree = ttk.Treeview(holder, columns=columns, show="headings",
                                 selectmode="browse")
        heads = {"stem": ("题干", 330, "w"), "qtype": ("题型", 74, "center"),
                 "subject": ("科目", 132, "w"), "chapter": ("章节", 112, "w"),
                 "done": ("作答", 54, "center"), "rate": ("正确率", 64, "center"),
                 "next": ("下次复习", 94, "center")}
        for key in columns:
            text, width, anchor = heads[key]
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor=anchor,
                             stretch=(key == "stem"))
        self.tree.tag_configure("odd", background="#FAFCFF")
        self.tree.tag_configure("even", background=theme.CARD)

        scroll = ttk.Scrollbar(holder, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda e: self.edit_question())

    def refresh(self):
        names = ["全部科目"] + [s["name"] for s in db.list_subjects()]
        current = self.subject_box.get()
        self.subject_box["values"] = names
        self.subject_box.set(current if current in names else names[0])

        subject_id = db.subject_id_of(self.subject_box.get())
        qtype = config.QTYPE_BY_LABEL.get(self.type_box.get())
        keyword = self.search.value()
        total = db.count_questions(subject_id=subject_id, qtype=qtype,
                                   keyword=keyword)
        pages = max(1, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        self.page = min(max(0, self.page), pages - 1)

        rows = db.list_questions(subject_id=subject_id, qtype=qtype, keyword=keyword,
                                 limit=self.PAGE_SIZE,
                                 offset=self.page * self.PAGE_SIZE)
        self.tree.delete(*self.tree.get_children())
        for i, q in enumerate(rows):
            next_date = q.get("next_date") or ""
            next_text = next_date[5:] if len(next_date) >= 10 else "未安排"
            self.tree.insert("", "end", iid=str(q["id"]),
                             tags=("odd" if i % 2 else "even",),
                             values=(q["stem"].replace("\n", " ")[:80],
                                     config.QTYPE_LABEL.get(q["qtype"], q["qtype"]),
                                     q.get("subject_name") or "未分类",
                                     q.get("chapter_name") or "",
                                     q.get("done_times") or 0,
                                     "{}%".format(int(q.get("accuracy") or 0)),
                                     next_text))
        self.status.configure(text="共 {} 题，当前显示 {} 题".format(total, len(rows)))
        self.page_label.configure(text="第 {} / {} 页".format(self.page + 1, pages))
        self.empty_hint.configure(text="还没有题，点右上角“新增题目”" if not rows else "")

    def _filter_changed(self):
        self.page = 0
        self.refresh()

    def prev_page(self):
        if self.page > 0:
            self.page -= 1
            self.refresh()

    def next_page(self):
        total = db.count_questions(
            subject_id=db.subject_id_of(self.subject_box.get()),
            qtype=config.QTYPE_BY_LABEL.get(self.type_box.get()),
            keyword=self.search.value())
        pages = max(1, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        if self.page + 1 < pages:
            self.page += 1
            self.refresh()

    def _on_search(self, _event):
        self.page = 0
        if self._search_job:
            self.after_cancel(self._search_job)
        self._search_job = self.after(260, self.refresh)

    def reset_filters(self):
        self.search.clear()
        self.subject_box.set("全部科目")
        self.type_box.set("全部题型")
        self.page = 0
        self.refresh()

    def _selected_id(self):
        selection = self.tree.selection()
        if not selection:
            return None
        return int(selection[0])

    def add_question(self):
        QuestionEditor(self, None, on_saved=self._after_change)

    def edit_question(self):
        qid = self._selected_id()
        if not qid:
            messagebox.showinfo("先选一道题", "在列表里点一行，再点编辑。", parent=self)
            return
        question = db.get_question(qid)
        if not question:
            return
        QuestionEditor(self, question, on_saved=self._after_change)

    def delete_question(self):
        qid = self._selected_id()
        if not qid:
            messagebox.showinfo("先选一道题", "在列表里点一行，再点删除。", parent=self)
            return
        question = db.get_question(qid)
        if not question:
            return
        if not messagebox.askyesno("删除题目",
                                   "确定删掉这道题吗？\n\n{}".format(
                                       question["stem"][:60]), parent=self):
            return
        db.delete_question(qid)
        self._after_change()

    def _after_change(self):
        self.refresh()
        self.app.refresh_all()

    def import_csv(self):
        path = filedialog.askopenfilename(
            parent=self, title="选择 CSV 文件",
            filetypes=[("CSV 文件", "*.csv"), ("全部文件", "*.*")])
        if not path:
            return
        try:
            added, skipped, errors = importer.import_csv(path)
        except Exception as exc:
            messagebox.showwarning("导入失败", str(exc), parent=self)
            return
        text = "导入完成：新增 {} 题".format(added)
        if skipped:
            text += "，跳过 {} 行".format(skipped)
        if errors:
            text += "\n\n" + "\n".join(errors[:8])
        messagebox.showinfo("导入结果", text, parent=self)
        self._after_change()

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            parent=self, title="导出题库", defaultextension=".csv",
            initialfile="学习题库.csv",
            filetypes=[("CSV 文件", "*.csv")])
        if not path:
            return
        try:
            count = importer.export_csv(path)
        except Exception as exc:
            messagebox.showwarning("导出失败", str(exc), parent=self)
            return
        messagebox.showinfo("导出完成", "已导出 {} 题到：\n{}".format(count, path),
                            parent=self)

    def save_template(self):
        path = filedialog.asksaveasfilename(
            parent=self, title="保存导入模板", defaultextension=".csv",
            initialfile="导入模板.csv",
            filetypes=[("CSV 文件", "*.csv")])
        if not path:
            return
        importer.write_template(path)
        messagebox.showinfo("模板已保存", path, parent=self)
