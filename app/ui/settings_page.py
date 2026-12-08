import os
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from .. import applog, bank, config, db
from . import components, theme
from .profile_dialog import (ProfileDialog, ask_new_profile,
                             manage_profile_password)
from .widgets import BasePage, page_header

log = applog.get_logger("ui")

def _section(card_body, title):
    tk.Label(card_body, text=title, bg=theme.CARD, fg=theme.TEXT,
             font=theme.FONT_H2, anchor="w").pack(fill="x")

class SettingRow(tk.Frame):
    def __init__(self, master, title):
        super().__init__(master, bg=theme.CARD)
        left = tk.Frame(self, bg=theme.CARD)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=title, bg=theme.CARD, fg=theme.TEXT_SOFT,
                 font=theme.FONT, anchor="w").pack(fill="x")
        self.right = tk.Frame(self, bg=theme.CARD)
        self.right.pack(side="right")

class SettingsPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._build()

    def _build(self):
        head, _ = page_header(self, "设置")
        head.pack(fill="x", padx=26, pady=(22, 14))

        grid = tk.Frame(self, bg=theme.BG)
        grid.pack(fill="both", expand=True, padx=26, pady=(0, 8))
        grid.columnconfigure(0, weight=1, uniform="col")
        grid.columnconfigure(1, weight=1, uniform="col")
        left = tk.Frame(grid, bg=theme.BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        right = tk.Frame(grid, bg=theme.BG)
        right.grid(row=0, column=1, sticky="nsew")

        self._build_data_card(left)
        self._build_rhythm_card(left)
        self._build_type_card(left)
        self._build_profile_card(right)
        self._build_subject_card(right)
        self._build_about_card(right)

        self.hint = tk.Label(self, text="", bg=theme.BG, fg=theme.OK,
                             font=theme.FONT_SM)
        self.hint.pack(pady=(0, 10))
        self._toast_job = None

    def _build_data_card(self, parent):
        card = components.Card(parent, pad=16, radius=16)
        card.pack(fill="x", pady=(0, 14))
        body = card.body
        _section(body, "数据存放")

        box = tk.Frame(body, bg="#F7FAFF", highlightthickness=1,
                       highlightbackground="#E3EAF4")
        box.pack(fill="x", pady=(10, 8))
        self.path_label = tk.Label(box, text="", bg="#F7FAFF", fg=theme.TEXT_SOFT,
                                   font=("Consolas", 9), anchor="w",
                                   justify="left", wraplength=380)
        self.path_label.pack(fill="x", padx=10, pady=8)

        btns = tk.Frame(body, bg=theme.CARD)
        btns.pack(fill="x")
        components.RoundButton(btns, "更换位置", self.change_location, width=88,
                               height=32, bg=theme.CARD).pack(side="left")
        components.RoundButton(btns, "立即备份", self.backup_now, kind="ghost",
                               width=88, height=32, bg=theme.CARD).pack(side="left", padx=6)
        components.RoundButton(btns, "恢复备份", self.restore_backup, kind="ghost",
                               width=88, height=32, bg=theme.CARD).pack(side="left", padx=(0, 6))
        components.RoundButton(btns, "打开文件夹", self.open_folder, kind="ghost",
                               width=92, height=32, bg=theme.CARD).pack(side="right")

    def _build_rhythm_card(self, parent):
        card = components.Card(parent, pad=16, radius=16)
        card.pack(fill="x", pady=(0, 14))
        body = card.body
        _section(body, "学习节奏")

        row1 = SettingRow(body, "每日复习上限")
        row1.pack(fill="x", pady=(12, 0))
        self.limit_var = tk.IntVar(value=int(config.get_user("daily_review_limit", 80)))
        spin1 = ttk.Spinbox(row1.right, from_=10, to=2000, increment=10, width=6,
                            textvariable=self.limit_var, font=theme.FONT_SM,
                            command=self._save_rhythm)
        spin1.pack()
        spin1.bind("<FocusOut>", lambda e: self._save_rhythm())
        spin1.bind("<Return>", lambda e: self._save_rhythm())

        row5 = SettingRow(body, "界面动效")
        row5.pack(fill="x", pady=(10, 0))
        self.anim_var = tk.BooleanVar(value=config.animation_enabled())
        tk.Checkbutton(row5.right, text="开启", variable=self.anim_var,
                       bg=theme.CARD, fg=theme.TEXT_SOFT, font=theme.FONT_SM,
                       activebackground=theme.CARD, selectcolor=theme.ACCENT_SOFT,
                       bd=0, highlightthickness=0,
                       command=self._save_animation).pack()

        row6 = SettingRow(body, "刷新数据")
        row6.pack(fill="x", pady=(10, 0))
        components.RoundButton(row6.right, "刷新", self.apply_rhythm, kind="ghost",
                               width=76, height=30, bg=theme.CARD).pack()

    def _build_type_card(self, parent):
        card = components.Card(parent, pad=16, radius=16)
        card.pack(fill="x")
        body = card.body
        _section(body, "题型分布")

        rows = tk.Frame(body, bg=theme.CARD)
        rows.pack(fill="x", pady=(10, 0))
        for i in range(2):
            rows.columnconfigure(i, weight=1, uniform="type")
        self.type_rows = {}
        for idx, key in enumerate(config.QTYPE_ORDER):
            row = tk.Frame(rows, bg=theme.CARD)
            row.grid(row=idx // 2, column=idx % 2, sticky="ew", pady=3,
                     padx=(0 if idx % 2 == 0 else 12, 0))
            dot = tk.Canvas(row, width=8, height=8, bg=theme.CARD,
                            highlightthickness=0)
            dot.create_oval(1, 1, 7, 7, fill=config.QTYPE_COLOR.get(key, theme.ACCENT),
                            outline="")
            dot.pack(side="left", padx=(0, 6))
            tk.Label(row, text=config.QTYPE_LABEL[key], bg=theme.CARD,
                     fg=theme.TEXT_SOFT, font=theme.FONT_TINY).pack(side="left")
            value = tk.Label(row, text="0 题", bg=theme.CARD, fg=theme.MUTED,
                             font=theme.FONT_TINY)
            value.pack(side="right")
            self.type_rows[key] = value

    def _build_profile_card(self, parent):
        card = components.Card(parent, pad=16, radius=16)
        card.pack(fill="x", pady=(0, 14))
        body = card.body
        _section(body, "学习档案")

        self.profile_label = tk.Label(body, text="", bg=theme.CARD,
                                      fg=theme.TEXT, font=theme.FONT_H2,
                                      anchor="w")
        self.profile_label.pack(fill="x", pady=(8, 8))

        btns = tk.Frame(body, bg=theme.CARD)
        btns.pack(fill="x")
        components.RoundButton(btns, "切换档案", self.switch_profile,
                               width=92, height=32,
                               bg=theme.CARD).pack(side="left")
        components.RoundButton(btns, "新建档案", self.new_profile, kind="ghost",
                               width=92, height=32,
                               bg=theme.CARD).pack(side="left", padx=6)
        components.RoundButton(btns, "档案密码", self.manage_password, kind="ghost",
                               width=92, height=32,
                               bg=theme.CARD).pack(side="left")

    def switch_profile(self):
        ProfileDialog(self.winfo_toplevel(), self._profile_chosen,
                      on_close=self.app.refresh_profile)

    def _profile_chosen(self, profile):
        if not profile:
            return
        self.app.switch_profile(profile)
        self._toast("已切换到「{}」".format(profile["name"]))

    def new_profile(self):
        try:
            profile = ask_new_profile(self)
        except (ValueError, PermissionError) as exc:
            messagebox.showwarning("新建失败", str(exc), parent=self)
            return
        if not profile:
            return
        self.app.switch_profile(profile)
        self._toast("已新建「{}」".format(profile["name"]))

    def manage_password(self):
        profile = db.active_profile()
        if not profile:
            return
        if manage_profile_password(self, profile):
            self.refresh()
            self._toast("档案密码已更新")

    def _build_subject_card(self, parent):
        card = components.Card(parent, pad=16, radius=16)
        card.pack(fill="x", pady=(0, 14))
        body = card.body
        _section(body, "科目与题库")

        table = tk.Frame(body, bg=theme.CARD)
        table.pack(fill="x", pady=(10, 8))
        self.subject_tree = ttk.Treeview(table, columns=("name", "count"),
                                          show="headings", height=5)
        self.subject_tree.heading("name", text="科目")
        self.subject_tree.heading("count", text="题数")
        self.subject_tree.column("name", width=200, anchor="w")
        self.subject_tree.column("count", width=60, anchor="center")
        scroll = ttk.Scrollbar(table, orient="vertical",
                               command=self.subject_tree.yview)
        self.subject_tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.subject_tree.pack(side="left", fill="x", expand=True)

        btns = tk.Frame(body, bg=theme.CARD)
        btns.pack(fill="x")
        components.RoundButton(btns, "新增科目", self.add_subject, kind="ghost",
                               width=88, height=32, bg=theme.CARD).pack(side="left")
        components.RoundButton(btns, "删除科目", self.delete_subject, kind="ghost",
                               width=88, height=32, bg=theme.CARD).pack(side="left", padx=6)
        self.reload_button = components.RoundButton(
            btns, "恢复内置题", self.reload_bank, kind="ghost",
            width=136, height=32, bg=theme.CARD)
        self.reload_button.pack(side="right")

    def _build_about_card(self, parent):
        card = components.Card(parent, pad=16, radius=16)
        card.pack(fill="both", expand=True)
        body = card.body
        _section(body, "关于软件")
        tk.Label(body, text="{} {}".format(config.APP_FULL_NAME, config.VERSION),
                 bg=theme.CARD, fg=theme.TEXT_SOFT, font=theme.FONT,
                 anchor="w").pack(fill="x", pady=(6, 0))

        log_row = tk.Frame(body, bg=theme.CARD)
        log_row.pack(fill="x", pady=(10, 0))
        components.RoundButton(log_row, "打开日志目录", self.open_log_folder,
                               kind="ghost", width=108, height=30,
                               bg=theme.CARD).pack(side="left")

    def refresh(self):
        self.path_label.configure(text=config.DB_PATH)
        profile = db.active_profile() or {}
        label = profile.get("name") or ""
        if profile.get("locked"):
            label = "{}    已加锁".format(label)
        self.profile_label.configure(text=label)
        self._refresh_subjects()
        self._sync_reload_button()
        counts = db.qtype_counts()
        for key, label in self.type_rows.items():
            label.configure(text="{} 题".format(counts.get(key, 0)))

    def _refresh_subjects(self):
        for item in self.subject_tree.get_children():
            self.subject_tree.delete(item)
        counts = db.subject_question_counts()
        for subject in db.list_subjects():
            self.subject_tree.insert("", "end", iid=str(subject["id"]),
                                     values=(subject["name"], counts.get(subject["id"], 0)))

    def _sync_reload_button(self):
        missing = bank.missing_count()
        manager = self.reload_button.winfo_manager()
        if missing:
            if not manager:
                self.reload_button.pack(side="right")
            self.reload_button.set_text("恢复内置题（{}）".format(missing))
        elif manager:
            self.reload_button.pack_forget()

    def _toast(self, text, color=theme.OK):
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self.hint.configure(text=text, fg=color)
        self._toast_job = self.after(2600, lambda: self.hint.configure(text=""))

    def _save_rhythm(self):
        try:
            limit = max(1, int(self.limit_var.get()))
        except (tk.TclError, ValueError):
            return
        config.set_user("daily_review_limit", limit)
        self.app._update_due()
        self._toast("已保存")

    def apply_rhythm(self):
        self._save_rhythm()
        self.app.refresh_all()
        self._toast("已刷新")

    def _save_animation(self):
        config.set_animation(self.anim_var.get())
        self._toast("动效已{}".format("开启" if self.anim_var.get() else "关闭"))

    def change_location(self):
        path = filedialog.asksaveasfilename(
            parent=self, title="选择新的数据文件位置",
            defaultextension=".db", initialfile="review.db",
            filetypes=[("数据库文件", "*.db"), ("全部文件", "*.*")])
        if not path:
            return
        move = messagebox.askyesnocancel(
            "怎么处理现有题库",
            "要把现在这份题库一起搬过去吗？\n\n"
            "是：连同题目和记录一起搬走，原文件删除\n"
            "否：在新位置新建一份空题库\n"
            "取消：什么都不做", parent=self)
        if move is None:
            return
        if (os.path.exists(path)
                and os.path.abspath(path) != os.path.abspath(config.DB_PATH)):
            if move:
                title = "目标已有数据库"
                text = ("目标位置已经有一份数据库，不能再把当前题库搬过去。\n"
                        "继续会直接打开目标库，原来的题库留在原处。继续？")
            else:
                title = "这个文件已经有了"
                text = ("目标位置已有一份数据库，会直接打开它，原来那份留在原处。继续？")
            if not messagebox.askyesno(title, text, parent=self):
                return
        try:
            changed = db.switch_database(path, move_current=bool(move))
        except Exception as exc:
            log.exception("更换数据位置失败")
            messagebox.showwarning("更换失败", str(exc), parent=self)
            return
        if not changed:
            messagebox.showinfo("位置没变", "选的就是当前这个文件。", parent=self)
            return
        self.refresh()
        self.app.refresh_profile()
        self._toast("数据位置已更换")

    def backup_now(self):
        try:
            target = db.backup_db()
        except Exception as exc:
            log.exception("备份数据库失败")
            messagebox.showwarning("备份失败", str(exc), parent=self)
            return
        messagebox.showinfo("备份完成", "已备份到：\n{}".format(target), parent=self)

    def restore_backup(self):
        path = filedialog.askopenfilename(
            parent=self, title="选择备份文件",
            initialdir=config.backup_dir(),
            filetypes=[("数据库文件", "*.db"), ("全部文件", "*.*")])
        if not path:
            return
        if not messagebox.askyesno("恢复备份",
                                    "恢复会用备份文件覆盖当前题库，现在的数据会丢。继续？",
                                    parent=self):
            return
        try:
            db.restore_db(path)
        except Exception as exc:
            log.exception("恢复备份失败")
            messagebox.showwarning("恢复失败", str(exc), parent=self)
            return
        self.refresh()
        self.app.refresh_profile()
        self._toast("已恢复备份")

    def _open_dir(self, folder):
        try:
            os.makedirs(folder, exist_ok=True)
            os.startfile(folder)
        except Exception as exc:
            messagebox.showwarning("打不开", str(exc), parent=self)

    def open_folder(self):
        self._open_dir(config.data_dir())

    def open_log_folder(self):
        self._open_dir(applog.log_dir())

    def add_subject(self):
        name = simpledialog.askstring("新增科目", "科目名称：", parent=self)
        if not name or not name.strip():
            return
        try:
            db.add_subject(name.strip())
        except Exception as exc:
            messagebox.showwarning("新增失败", str(exc), parent=self)
            return
        self._refresh_subjects()
        self.app.refresh_all()
        self._toast("科目已添加")

    def delete_subject(self):
        selection = self.subject_tree.selection()
        if not selection:
            messagebox.showinfo("先选一个科目", "在列表里点一行再删。", parent=self)
            return
        subject_id = int(selection[0])
        name = self.subject_tree.item(selection[0], "values")[0]
        count = self.subject_tree.item(selection[0], "values")[1]
        if not messagebox.askyesno("删除科目",
                                    "删掉「{}」会连同下面 {} 道题一起删，确定？".format(
                                        name, count), parent=self):
            return
        try:
            db.delete_subject(subject_id)
        except Exception as exc:
            messagebox.showwarning("删除失败", str(exc), parent=self)
            return
        self._refresh_subjects()
        self.app.refresh_all()
        self._toast("科目已删除", theme.BAD)

    def reload_bank(self):
        try:
            added = bank.restore_missing()
        except Exception as exc:
            messagebox.showwarning("恢复失败", str(exc), parent=self)
            return
        self._refresh_subjects()
        self._sync_reload_button()
        self.app.refresh_all()
        if added:
            self._toast("已恢复 {} 道内置题".format(added))
        else:
            self._toast("题库完整，没有缺题")
