import tkinter as tk

from .. import config, db
from . import theme
from .winfix import guard_restore
from .practice_page import PracticePage
from .question_page import QuestionPage
from .review_page import ReviewPage
from .settings_page import SettingsPage
from .stats_page import StatsPage

NAV = [
    ("review", "复", "今日复习"),
    ("practice", "练", "自由练习"),
    ("question", "库", "题库管理"),
    ("stats", "计", "学习统计"),
    ("settings", "设", "设置"),
]

class NavItem(tk.Frame):
    def __init__(self, master, glyph, text, command):
        super().__init__(master, bg=theme.SIDEBAR, cursor="hand2")
        self.command = command
        self.active_flag = False

        self.bar = tk.Frame(self, bg=theme.SIDEBAR, width=3)
        self.bar.pack(side="left", fill="y")

        self.badge = tk.Canvas(self, width=26, height=26, bg=theme.SIDEBAR,
                               highlightthickness=0, bd=0)
        self.badge.pack(side="left", padx=(13, 10), pady=10)
        self._glyph = glyph
        self._draw_badge(False)

        self.label = tk.Label(self, text=text, bg=theme.SIDEBAR,
                              fg=theme.SIDEBAR_TEXT, font=theme.FONT,
                              anchor="w")
        self.label.pack(side="left", fill="x", expand=True)

        for widget in (self, self.label, self.badge):
            widget.bind("<Button-1>", lambda e: self.command())
            widget.bind("<Enter>", self._enter)
            widget.bind("<Leave>", self._leave)

    def _draw_badge(self, active):
        self.badge.delete("all")
        fill = theme.ACCENT if active else theme.SIDEBAR_HOVER
        fg = "#FFFFFF" if active else theme.SIDEBAR_TEXT
        self.badge.create_oval(1, 1, 25, 25, fill=fill, outline="")
        self.badge.create_text(13, 13, text=self._glyph, fill=fg,
                               font=("Microsoft YaHei UI", 9, "bold"))

    def _enter(self, _event):
        if not self.active_flag:
            self._paint(theme.SIDEBAR_HOVER)

    def _leave(self, _event):
        if not self.active_flag:
            self._paint(theme.SIDEBAR)

    def _paint(self, bg):
        self.configure(bg=bg)
        self.label.configure(bg=bg)
        self.badge.configure(bg=bg)
        self.bar.configure(bg=theme.ACCENT if self.active_flag else bg)

    def set_active(self, flag):
        self.active_flag = flag
        self._paint(theme.SIDEBAR_ACTIVE if flag else theme.SIDEBAR)
        self.label.configure(fg="#FFFFFF" if flag else theme.SIDEBAR_TEXT,
                             font=("Microsoft YaHei UI", 10,
                                   "bold" if flag else "normal"))
        self._draw_badge(flag)

class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        profile = db.active_profile() or {}
        self.title("{} {} - {}".format(config.APP_NAME, config.VERSION,
                                      profile.get("name", "")))
        self.configure(bg=theme.BG)
        theme.apply_style(self)
        self.minsize(1080, 720)
        self._center(1240, 820)

        self.pages = {}
        self.nav_items = {}
        self.current = None

        self._build_sidebar()
        self._build_content()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        guard_restore(self)
        self.select("review")
        self.after(300, self._tick_due)

    def switch_profile(self, profile):
        if not profile:
            return
        db.set_active_profile(profile["id"])
        self._apply_profile()

    def refresh_profile(self):
        self._apply_profile()

    def _apply_profile(self):
        profile = db.active_profile() or {}
        self.title("{} {} - {}".format(config.APP_NAME, config.VERSION,
                                      profile.get("name", "")))
        for page in self.pages.values():
            reset = getattr(page, "reset_for_profile", None)
            if reset:
                try:
                    reset()
                except Exception:
                    pass
        self.refresh_all()

    def _center(self, width, height):
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        width = min(width, screen_w - 80)
        height = min(height, screen_h - 90)
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2 - 20)
        self.geometry("{}x{}+{}+{}".format(width, height, x, y))

    def _build_sidebar(self):
        side = tk.Frame(self, bg=theme.SIDEBAR, width=212)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)

        brand = tk.Frame(side, bg=theme.SIDEBAR)
        brand.pack(fill="x", padx=16, pady=(22, 18))
        logo = tk.Canvas(brand, width=38, height=38, bg=theme.SIDEBAR,
                         highlightthickness=0, bd=0)
        logo.pack(side="left")
        logo.create_oval(0, 0, 38, 38, fill=theme.ACCENT, outline="")
        logo.create_text(19, 19, text="燧", fill="#FFFFFF",
                         font=("Microsoft YaHei UI", 14, "bold"))
        text_box = tk.Frame(brand, bg=theme.SIDEBAR)
        text_box.pack(side="left", padx=(10, 0))
        tk.Label(text_box, text=config.APP_NAME, bg=theme.SIDEBAR, fg="#FFFFFF",
                 font=("Microsoft YaHei UI", 12, "bold"), anchor="w").pack(fill="x")

        tk.Frame(side, bg="#1B2A42", height=1).pack(fill="x", padx=16, pady=(0, 8))

        for key, glyph, text in NAV:
            item = NavItem(side, glyph, text, lambda k=key: self.select(k))
            item.pack(fill="x")
            self.nav_items[key] = item

        footer = tk.Frame(side, bg=theme.SIDEBAR)
        footer.pack(side="bottom", fill="x", padx=14, pady=16)
        panel = tk.Frame(footer, bg=theme.SIDEBAR_HOVER)
        panel.pack(fill="x")
        tk.Label(panel, text="待复习", bg=theme.SIDEBAR_HOVER, fg="#8FA2BA",
                 font=theme.FONT_TINY, anchor="w").pack(fill="x", padx=12, pady=(9, 0))
        row = tk.Frame(panel, bg=theme.SIDEBAR_HOVER)
        row.pack(fill="x", padx=12, pady=(0, 10))
        self.due_label = tk.Label(row, text="0", bg=theme.SIDEBAR_HOVER,
                                  fg="#FFFFFF",
                                  font=("Microsoft YaHei UI", 20, "bold"))
        self.due_label.pack(side="left")
        tk.Label(row, text="题", bg=theme.SIDEBAR_HOVER, fg="#8FA2BA",
                 font=theme.FONT_SM).pack(side="left", padx=(3, 0), pady=(8, 0))

    def _build_content(self):
        self.content = tk.Frame(self, bg=theme.BG)
        self.content.pack(side="left", fill="both", expand=True)

        for key, cls in (("review", ReviewPage), ("practice", PracticePage),
                         ("question", QuestionPage), ("stats", StatsPage),
                         ("settings", SettingsPage)):
            self.pages[key] = cls(self.content, self)

    def select(self, key):
        if key not in self.pages:
            return
        if self.current and self.current != key:
            self.pages[self.current].pack_forget()
        page = self.pages[key]
        page.pack(fill="both", expand=True)
        self.current = key
        for name, item in self.nav_items.items():
            item.set_active(name == key)
        page.refresh()
        self._update_due()

    def refresh_all(self):
        for page in self.pages.values():
            try:
                page.refresh()
            except Exception:
                pass
        self._update_due()

    def _update_due(self):
        try:
            self.due_label.configure(text=str(db.review_plan()["available"]))
        except Exception:
            pass

    def _tick_due(self):
        self._update_due()
        self.after(15000, self._tick_due)

    def _on_close(self):
        try:
            db.close_conn()
        except Exception:
            pass
        self.destroy()
