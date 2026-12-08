import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from .. import db
from . import components, theme
from .winfix import guard_restore, lock_modal

def _center_on(window, parent):
    window.update_idletasks()
    w = window.winfo_width()
    h = window.winfo_height()
    if parent is not None and parent.winfo_viewable():
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 2)
    else:
        x = max(0, (window.winfo_screenwidth() - w) // 2)
        y = max(0, (window.winfo_screenheight() - h) // 2 - 30)
    window.geometry("+{}+{}".format(max(0, x), max(0, y)))

class _Dialog(tk.Toplevel):
    def __init__(self, parent, title, width, height):
        super().__init__(parent)
        self.owner = parent.winfo_toplevel() if parent is not None else None
        self.parent = self.owner
        self.result = None
        self.title(title)
        self.configure(bg=theme.BG)
        self.resizable(False, False)
        self.geometry("{}x{}".format(width, height))
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        if (self.owner is not None and self.owner is not self
                and self.owner.winfo_viewable()):
            self.transient(self.owner)
        self.bind("<Escape>", lambda e: self._cancel())

    def _open(self):
        try:
            self.deiconify()
            self.lift()
            self.grab_set()
            lock_modal(self)
            self.focus_force()
            _center_on(self, self.parent)
        except tk.TclError:
            pass

    def _release(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()

    def _cancel(self):
        self.result = None
        self._release()

    def _accept(self, result):
        self.result = result
        self._release()

def _entry(parent, show=None):
    return tk.Entry(parent, font=theme.FONT, relief="flat", bg="#F5F8FC",
                    highlightthickness=1, highlightbackground=theme.BORDER,
                    highlightcolor=theme.ACCENT, show=show, width=26)

class PasswordPrompt(_Dialog):
    def __init__(self, parent, title, prompt):
        super().__init__(parent, title, 430, 236)
        body = tk.Frame(self, bg=theme.CARD)
        body.pack(fill="both", expand=True, padx=22, pady=20)

        tk.Label(body, text=prompt, bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT, anchor="w", justify="left",
                 wraplength=360).pack(fill="x", pady=(0, 12))
        self.entry = _entry(body, show="*")
        self.entry.pack(fill="x", ipady=7)
        self.entry.bind("<Return>", lambda e: self._ok())

        bar = tk.Frame(body, bg=theme.CARD)
        bar.pack(fill="x", pady=(18, 0))
        components.RoundButton(bar, "取消", self._cancel, kind="ghost",
                               width=80, height=34, bg=theme.CARD).pack(side="right")
        components.RoundButton(bar, "确定", self._ok, width=80, height=34,
                               bg=theme.CARD).pack(side="right", padx=(0, 8))
        self.after(60, self._open)
        self.after(90, self.entry.focus_set)

    def _ok(self):
        value = self.entry.get()
        if not value:
            messagebox.showwarning("请输入密码", "密码不能为空。", parent=self)
            return
        self._accept(value)

class ProfileEditor(_Dialog):
    def __init__(self, parent, title="新建学习档案"):
        super().__init__(parent, title, 440, 392)
        body = tk.Frame(self, bg=theme.CARD)
        body.pack(fill="both", expand=True, padx=24, pady=20)

        tk.Label(body, text="档案名称", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM, anchor="w").pack(fill="x")
        self.name_entry = _entry(body)
        self.name_entry.pack(fill="x", pady=(4, 14), ipady=7)

        tk.Label(body, text="密码（可留空）", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM, anchor="w").pack(fill="x")
        self.password_entry = _entry(body, show="*")
        self.password_entry.pack(fill="x", pady=(4, 10), ipady=7)

        tk.Label(body, text="确认密码", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM, anchor="w").pack(fill="x")
        self.confirm_entry = _entry(body, show="*")
        self.confirm_entry.pack(fill="x", pady=(4, 0), ipady=7)
        self.confirm_entry.bind("<Return>", lambda e: self._ok())

        bar = tk.Frame(body, bg=theme.CARD)
        bar.pack(fill="x", pady=(20, 0))
        components.RoundButton(bar, "取消", self._cancel, kind="ghost",
                               width=80, height=34, bg=theme.CARD).pack(side="right")
        components.RoundButton(bar, "保存", self._ok, width=80, height=34,
                               bg=theme.CARD).pack(side="right", padx=(0, 8))
        self.after(60, self._open)
        self.after(90, self.name_entry.focus_set)

    def _ok(self):
        name = self.name_entry.get().strip()
        password = self.password_entry.get()
        if not name:
            messagebox.showwarning("档案名称为空", "请填写档案名称。", parent=self)
            return
        if len(name) > 20:
            messagebox.showwarning("档案名称太长", "档案名称最多 20 个字。", parent=self)
            return
        if password and password != self.confirm_entry.get():
            messagebox.showwarning("两次密码不一致", "请重新确认密码。", parent=self)
            return
        self._accept({"name": name, "password": password})

class PasswordManager(_Dialog):
    def __init__(self, parent, profile):
        self.profile = profile
        self.changed = False
        super().__init__(parent, "档案密码 - {}".format(profile["name"]), 440, 430)
        self.body = tk.Frame(self, bg=theme.CARD)
        self.body.pack(fill="both", expand=True, padx=24, pady=20)

        if profile.get("locked"):
            tk.Label(self.body, text="当前密码", bg=theme.CARD, fg=theme.MUTED,
                     font=theme.FONT_SM, anchor="w").pack(fill="x")
            self.old_entry = _entry(self.body, show="*")
            self.old_entry.pack(fill="x", pady=(4, 12), ipady=7)
        else:
            self.old_entry = None

        tk.Label(self.body, text="新密码", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM, anchor="w").pack(fill="x")
        self.new_entry = _entry(self.body, show="*")
        self.new_entry.pack(fill="x", pady=(4, 10), ipady=7)

        tk.Label(self.body, text="确认新密码", bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM, anchor="w").pack(fill="x")
        self.confirm_entry = _entry(self.body, show="*")
        self.confirm_entry.pack(fill="x", pady=(4, 0), ipady=7)
        self.confirm_entry.bind("<Return>", lambda e: self._save())

        bar = tk.Frame(self.body, bg=theme.CARD)
        bar.pack(fill="x", pady=(20, 0))
        components.RoundButton(bar, "取消", self._cancel, kind="ghost",
                               width=80, height=34, bg=theme.CARD).pack(side="right")
        components.RoundButton(bar, "保存", self._save, width=80, height=34,
                               bg=theme.CARD).pack(side="right", padx=(0, 8))
        if profile.get("locked"):
            components.RoundButton(bar, "移除密码", self._remove, kind="danger",
                                   width=92, height=34,
                                   bg=theme.CARD).pack(side="left")
        self.after(60, self._open)
        self.after(90, (self.old_entry or self.new_entry).focus_set)

    def _old_password(self):
        return self.old_entry.get() if self.old_entry is not None else None

    def _save(self):
        new = self.new_entry.get()
        if len(new) < 4 or len(new) > 64:
            messagebox.showwarning("密码长度不对", "密码要 4 到 64 位。", parent=self)
            return
        if new != self.confirm_entry.get():
            messagebox.showwarning("两次密码不一致", "请重新确认密码。", parent=self)
            return
        try:
            db.set_profile_password(self.profile["id"], new, self._old_password())
        except (ValueError, PermissionError) as exc:
            messagebox.showwarning("保存失败", str(exc), parent=self)
            return
        self.changed = True
        self._close()

    def _remove(self):
        if not messagebox.askyesno(
                "移除密码",
                "移除后，这个档案不再需要密码就能进入。确定？",
                parent=self):
            return
        try:
            db.clear_profile_password(self.profile["id"], self._old_password())
        except (ValueError, PermissionError) as exc:
            messagebox.showwarning("移除失败", str(exc), parent=self)
            return
        self.changed = True
        self._close()

    def _close(self):
        self._release()

class _ProfileWindow:


    chosen = None

    def _init_chooser(self, master, on_done, on_close):
        self.master = master
        self.on_done = on_done
        self.on_close = on_close
        self.selected_id = None
        self.title("选择学习档案")
        self.configure(bg=theme.BG)
        self.resizable(False, False)
        self.geometry("700x540")
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self._build()
        self._load()
        if master is None:
            guard_restore(self)
        else:
            lock_modal(self)
        self.after(60, self._finish_open)

    def _finish_open(self):
        try:
            self.deiconify()
            self.lift()
            self.attributes("-topmost", True)
            self._top_job = self._root().after(400, self._drop_topmost)
            self.grab_set()
            self.focus_force()
            _center_on(self, self.master)
        except tk.TclError:
            pass

    def _drop_topmost(self):
        try:
            if self.winfo_exists():
                self.attributes("-topmost", False)
        except tk.TclError:
            pass

    def _build(self):
        head = tk.Frame(self, bg=theme.BG)
        head.pack(fill="x", padx=28, pady=(24, 12))
        tk.Label(head, text="选择学习档案", bg=theme.BG, fg=theme.TEXT,
                 font=theme.FONT_H1, anchor="w").pack(fill="x")

        card = components.Card(self, pad=14, radius=16)
        card.pack(fill="both", expand=True, padx=28, pady=(0, 12))

        self.tree = ttk.Treeview(card.body,
                                 columns=("name", "lock", "answered", "last"),
                                 show="headings", height=10)
        self.tree.heading("name", text="档案")
        self.tree.heading("lock", text="锁")
        self.tree.heading("answered", text="已答")
        self.tree.heading("last", text="最近作答")
        self.tree.column("name", width=270, anchor="w")
        self.tree.column("lock", width=64, anchor="center")
        self.tree.column("answered", width=66, anchor="center")
        self.tree.column("last", width=150, anchor="center")
        self.tree.tag_configure("locked", foreground=theme.WARN)
        scroll = ttk.Scrollbar(card.body, orient="vertical",
                               command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda e: self._enter())

        bar = tk.Frame(self, bg=theme.BG)
        bar.pack(fill="x", padx=28, pady=(0, 24))
        components.RoundButton(bar, "进入", self._enter, width=96,
                               height=36, bg=theme.BG).pack(side="right")
        components.RoundButton(bar, "新建档案", self._new, kind="ghost",
                               width=100, height=36, bg=theme.BG).pack(
            side="left", padx=(0, 8))
        components.RoundButton(bar, "重命名", self._rename, kind="ghost",
                               width=88, height=36, bg=theme.BG).pack(
            side="left", padx=(0, 8))
        components.RoundButton(bar, "密码", self._password, kind="ghost",
                               width=76, height=36, bg=theme.BG).pack(
            side="left", padx=(0, 8))
        components.RoundButton(bar, "删除", self._delete, kind="ghost",
                               width=76, height=36, bg=theme.BG).pack(side="left")

    def _load(self, select_id=None):
        for item in self.tree.get_children():
            self.tree.delete(item)
        profiles = db.list_profiles()
        active = db.active_profile_id()
        for item in profiles:
            last = (item.get("last_answer") or "")[:10]
            tags = ("locked",) if item.get("locked") else ()
            self.tree.insert("", "end", iid=str(item["id"]),
                             values=(item["name"],
                                     "已锁" if item.get("locked") else "—",
                                     "{} 题".format(item["answered"]),
                                     last or "—"),
                             tags=tags)
        if not profiles:
            return
        if select_id is None:
            select_id = active if any(p["id"] == active for p in profiles) else profiles[0]["id"]
        iid = str(select_id)
        if self.tree.exists(iid):
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.tree.see(iid)
            self.selected_id = int(select_id)

    def _on_select(self, _event=None):
        selection = self.tree.selection()
        if selection:
            self.selected_id = int(selection[0])

    def _selected_profile(self):
        if self.selected_id is None:
            return None
        return db.get_profile(self.selected_id)

    def _ask_profile_password(self, profile, title=None, prompt=None):
        dialog = PasswordPrompt(
            self,
            title or "解锁学习档案",
            prompt or "「{}」已加锁，请输入密码。".format(profile["name"]))
        self.wait_window(dialog)
        return dialog.result

    def _password_for(self, profile, action):

        if not profile.get("locked"):
            return True, None
        password = self._ask_profile_password(
            profile, "验证密码", "{}「{}」需要先输入密码。".format(action, profile["name"]))
        if password is None:
            return False, None
        if not db.verify_profile_password(profile["id"], password):
            messagebox.showwarning("密码不正确", "再试一次。", parent=self)
            return False, None
        return True, password

    def _enter(self):
        profile = self._selected_profile()
        if not profile:
            messagebox.showinfo("先选一个档案", "在列表里点一个档案再进入。", parent=self)
            return
        if profile.get("locked"):
            password = self._ask_profile_password(profile)
            if password is None:
                return
            if not db.unlock_profile(profile["id"], password):
                messagebox.showwarning("密码不正确", "再试一次。", parent=self)
                return
        try:
            db.set_active_profile(profile["id"])
        except (ValueError, PermissionError) as exc:
            messagebox.showwarning("打不开", str(exc), parent=self)
            return
        self._done(db.get_profile(profile["id"]))

    def _new(self):
        dialog = ProfileEditor(self)
        self.wait_window(dialog)
        if not dialog.result:
            return
        try:
            profile = db.create_profile(dialog.result["name"],
                                        dialog.result["password"])
        except (ValueError, PermissionError) as exc:
            messagebox.showwarning("新建失败", str(exc), parent=self)
            return
        self._load(select_id=profile["id"])

    def _rename(self):
        profile = self._selected_profile()
        if not profile:
            messagebox.showinfo("先选一个档案", "在列表里点一个档案再重命名。", parent=self)
            return
        ok, password = self._password_for(profile, "修改")
        if not ok:
            return
        name = simpledialog.askstring("重命名档案", "档案名称：",
                                      initialvalue=profile["name"], parent=self)
        if name is None:
            return
        try:
            db.rename_profile(profile["id"], name, password)
        except (ValueError, PermissionError) as exc:
            messagebox.showwarning("重命名失败", str(exc), parent=self)
            return
        self._load(select_id=profile["id"])

    def _password(self):
        profile = self._selected_profile()
        if not profile:
            messagebox.showinfo("先选一个档案", "在列表里点一个档案再设置密码。", parent=self)
            return
        dialog = PasswordManager(self, profile)
        self.wait_window(dialog)
        if dialog.changed:
            self._load(select_id=profile["id"])

    def _delete(self):
        profile = self._selected_profile()
        if not profile:
            messagebox.showinfo("先选一个档案", "在列表里点一个档案再删除。", parent=self)
            return
        if profile["id"] == db.active_profile_id():
            messagebox.showinfo("不能删除当前档案",
                                "先切换到其他档案，再删除这个。", parent=self)
            return
        ok, password = self._password_for(profile, "删除")
        if not ok:
            return
        if not messagebox.askyesno(
                "删除学习档案",
                "删除「{}」会清掉这个档案的全部答题记录和复习进度，题库不受影响。确定？".format(
                    profile["name"]), parent=self):
            return
        try:
            db.delete_profile(profile["id"], password)
        except (ValueError, PermissionError) as exc:
            messagebox.showwarning("删除失败", str(exc), parent=self)
            return
        self._load()

    def _cancel(self):
        self._done(None)

    def _release(self):
        if getattr(self, "_top_job", None):
            try:
                self._root().after_cancel(self._top_job)
            except tk.TclError:
                pass
            self._top_job = None
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()

    def _done(self, profile):
        self.chosen = profile
        self._release()
        if self.on_done:
            self.on_done(profile)
        if self.on_close:
            self.on_close()

class ProfileDialog(_ProfileWindow, tk.Toplevel):


    def __init__(self, master, on_done=None, on_close=None):
        tk.Toplevel.__init__(self, master)
        self._init_chooser(master, on_done, on_close)

class StartupChooser(_ProfileWindow, tk.Tk):


    def __init__(self):
        tk.Tk.__init__(self)
        theme.apply_style(self)
        self._init_chooser(None, None, None)

def ask_new_profile(parent):
    dialog = ProfileEditor(parent)
    parent.wait_window(dialog)
    if not dialog.result:
        return None
    return db.create_profile(dialog.result["name"], dialog.result["password"])

def manage_profile_password(parent, profile):
    dialog = PasswordManager(parent, profile)
    parent.wait_window(dialog)
    return dialog.changed

def choose_profile(on_ready=None):
    window = StartupChooser()
    if on_ready:
        on_ready(window)
    window.mainloop()
    return window.chosen
