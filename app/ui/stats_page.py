import tkinter as tk
from tkinter import ttk

from .. import db, stats
from . import components, theme
from .widgets import BasePage, page_header

class KpiCard(components.Card):
    def __init__(self, master, title, glyph, tint, fore, unit=""):
        super().__init__(master, pad=14, radius=14)
        body = self.body

        top = tk.Frame(body, bg=theme.CARD)
        top.pack(fill="x")
        badge = tk.Canvas(top, width=34, height=34, bg=theme.CARD,
                         highlightthickness=0, bd=0)
        badge.pack(side="left")
        badge.create_oval(1, 1, 33, 33, fill=tint, outline="")
        badge.create_text(17, 17, text=glyph, fill=fore,
                          font=("Microsoft YaHei UI", 11, "bold"))
        tk.Label(top, text=title, bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM).pack(side="left", padx=(9, 0))

        line = tk.Frame(body, bg=theme.CARD)
        line.pack(fill="x", pady=(8, 0))
        self.value = tk.Label(line, text="0", bg=theme.CARD, fg=theme.TEXT,
                              font=theme.FONT_NUM)
        self.value.pack(side="left")
        if unit:
            tk.Label(line, text=unit, bg=theme.CARD, fg=theme.MUTED,
                     font=theme.FONT_SM).pack(side="left", padx=(4, 0), pady=(8, 0))

        self.note = tk.Label(body, text="", bg=theme.CARD, fg="#93A2B7",
                             font=theme.FONT_TINY, anchor="w")
        self.note.pack(fill="x", pady=(2, 0))
        self._shown = 0.0

    def set(self, value, note="", decimals=0):
        self.note.configure(text=note)
        start = self._shown
        target = float(value)
        self._shown = target

        def frame(t):
            current = start + (target - start) * t
            self.value.configure(text="{:.{}f}".format(current, decimals))

        if not self.winfo_exists():
            return
        components.animate(self, 520, frame)

class TrendChart(tk.Canvas):
    def __init__(self, master, bg=theme.CARD):
        super().__init__(master, bg=bg, highlightthickness=0, bd=0)
        self.data = []
        self._t = 1.0
        self.bind("<Configure>", lambda e: self._draw(self._t))

    def set_data(self, data, animate_it=True):
        self.data = data
        self._t = 0.0 if animate_it else 1.0
        if animate_it:
            components.animate(self, 700, self._draw)
        else:
            self._draw(1.0)

    def _draw(self, t):
        self._t = t
        if not self.winfo_exists():
            return
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 80 or h < 60:
            return
        left, right, top, bottom = 34, 10, 14, 24
        plot_w = w - left - right
        plot_h = h - top - bottom
        data = self.data or []
        peak = max([d["count"] for d in data] + [4])
        empty = not any(d["count"] for d in data)
        for i in range(4):
            y = top + plot_h * i / 3
            self.create_line(left, y, w - right, y, fill="#EEF2F8")
            self.create_text(left - 6, y, text=str(int(peak * (3 - i) / 3)),
                             anchor="e", fill="#A7B4C6", font=theme.FONT_TINY)

        if not data:
            return
        n = len(data)
        slot = plot_w / n
        bar_w = max(5, min(16, slot * 0.42))
        base = top + plot_h

        step = 1 if slot > 34 else 2
        for i, d in enumerate(data):
            if not i % step:
                self.create_text(left + slot * (i + 0.5), h - 8, text=d["label"],
                                 fill="#A7B4C6", font=theme.FONT_TINY)

        if empty:
            self.create_text(w / 2, top + plot_h / 2,
                             text="这段时间还没有作答，做几道题就有曲线了",
                             fill="#A7B4C6", font=theme.FONT_SM)
            return

        for i, d in enumerate(data):
            cx = left + slot * (i + 0.5)
            bh = plot_h * (d["count"] / peak) * t
            if bh < 1:
                continue
            x1, x2 = cx - bar_w / 2, cx + bar_w / 2
            components.round_rect(self, x1, base - bh, x2, base, 4,
                                  fill="#C9DBFF", outline="")

        points = []
        for i, d in enumerate(data):
            cx = left + slot * (i + 0.5)
            y = base - plot_h * (d["correct"] / peak) * t
            points.extend([cx, y])
        if len(points) >= 4:
            area = [points[0], base] + points + [points[-2], base]
            self.create_polygon(area, fill="#E8F7F0", outline="")
            self.create_line(*points, fill=theme.OK, width=2)
            for i in range(0, len(points), 2):
                self.create_oval(points[i] - 3, points[i + 1] - 3,
                                 points[i] + 3, points[i + 1] + 3,
                                 fill="#FFFFFF", outline=theme.OK, width=2)

class ChapterChart(tk.Canvas):
    def __init__(self, master, bg=theme.CARD):
        super().__init__(master, bg=bg, highlightthickness=0, bd=0)
        self.rows = []
        self._t = 1.0
        self.bind("<Configure>", lambda e: self._draw(self._t))

    def set_data(self, rows, animate_it=True):
        self.rows = rows
        if animate_it:
            components.animate(self, 760, self._draw)
        else:
            self._draw(1.0)

    def _draw(self, t):
        if not self.winfo_exists():
            return
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 120 or h < 40:
            return
        if not self.rows:
            self.create_text(w / 2, h / 2, text="还没有作答记录，做几道题这里就有数据了",
                             fill="#A7B4C6", font=theme.FONT_SM)
            return
        name_w, value_w = 236, 92
        bar_x1 = name_w + 10
        bar_x2 = w - value_w
        count = len(self.rows)
        row_h = min(46, h / count)
        offset = max(0, (h - row_h * count) / 2)
        max_chars = max(8, int(name_w / 12.5))
        for i, row in enumerate(self.rows):
            y = offset + i * row_h + row_h / 2
            rate = row["rate"]
            color = (theme.OK if rate >= 80 else theme.ACCENT if rate >= 60
                     else theme.WARN if rate >= 40 else theme.BAD)
            label = row["chapter"]
            if len(label) > max_chars:
                label = label[:max_chars - 1] + "…"
            self.create_text(0, y, text=label, anchor="w",
                             fill=theme.TEXT_SOFT, font=theme.FONT_SM)
            components.round_rect(self, bar_x1, y - 5, bar_x2, y + 5, 5,
                                  fill="#EEF2F8", outline="")
            width = (bar_x2 - bar_x1) * min(1.0, rate / 100.0) * t
            if width > 1:
                components.round_rect(self, bar_x1, y - 5, bar_x1 + width, y + 5, 5,
                                      fill=color, outline="")
            self.create_text(bar_x1 + width + 8, y, anchor="w",
                             text="{:.0f}%".format(rate), fill=color,
                             font=("Microsoft YaHei UI", 9, "bold"))
            self.create_text(w, y, anchor="e",
                             text="{} 题".format(row["total"]),
                             fill="#A7B4C6", font=theme.FONT_TINY)

class MasteryBar(tk.Canvas):
    LEVELS = [(3, "熟练", theme.OK), (2, "熟悉", theme.ACCENT),
              (1, "初记", theme.WARN), (0, "生疏", theme.BAD)]

    def __init__(self, master, bg=theme.CARD):
        super().__init__(master, bg=bg, highlightthickness=0, bd=0, height=18)
        self.counts = {}
        self._t = 1.0
        self.bind("<Configure>", lambda e: self._draw(self._t))

    def set_data(self, counts):
        self.counts = counts
        components.animate(self, 650, self._draw)

    def _draw(self, t):
        if not self.winfo_exists():
            return
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60:
            return
        total = sum(self.counts.values()) or 1
        components.round_rect(self, 0, 3, w, h - 3, (h - 6) / 2,
                              fill="#EEF2F8", outline="")
        x = 0
        for level, _name, color in self.LEVELS:
            share = self.counts.get(level, 0) / total
            width = (w) * share * t
            if width > 1:
                components.round_rect(self, x, 3, x + width, h - 3, (h - 6) / 2,
                                      fill=color, outline="")
            x += width

class StatsPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._build()

    def _build(self):
        head, right = page_header(self, "学习统计")
        head.pack(fill="x", padx=26, pady=(22, 14))

        self.range_box = ttk.Combobox(right, state="readonly", width=10,
                                      font=theme.FONT_SM,
                                      values=["近 7 天", "近 14 天", "近 30 天"])
        self.range_box.set("近 14 天")
        self.range_box.pack(side="left", padx=(0, 8))
        self.range_box.bind("<<ComboboxSelected>>", lambda e: self.refresh())

        components.RoundButton(right, "刷新数据", self.refresh, kind="ghost",
                               width=96, height=34, bg=theme.BG).pack(side="left")

        grid = tk.Frame(self, bg=theme.BG)
        grid.pack(fill="x", padx=26)
        for i in range(4):
            grid.columnconfigure(i, weight=1, uniform="kpi")
        self.kpi_total = KpiCard(grid, "题库总量", "题", theme.ACCENT_SOFT,
                                 theme.ACCENT, "题")
        self.kpi_done = KpiCard(grid, "累计作答", "答", theme.CYAN_SOFT,
                                theme.CYAN, "次")
        self.kpi_rate = KpiCard(grid, "总正确率", "率", theme.OK_SOFT,
                                theme.OK, "%")
        self.kpi_due = KpiCard(grid, "待复习", "待", theme.WARN_SOFT,
                               theme.WARN, "题")
        for i, card in enumerate((self.kpi_total, self.kpi_done,
                                  self.kpi_rate, self.kpi_due)):
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))

        middle = tk.Frame(self, bg=theme.BG)
        middle.pack(fill="both", expand=True, padx=26, pady=14)
        middle.columnconfigure(0, weight=7, uniform="mid")
        middle.columnconfigure(1, weight=4, uniform="mid")
        middle.rowconfigure(0, weight=1)

        trend_card = components.Card(middle, pad=16, radius=16)
        trend_card.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        t_head = tk.Frame(trend_card.body, bg=theme.CARD)
        t_head.pack(fill="x")
        tk.Label(t_head, text="作答趋势", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_H2).pack(side="left")
        legend = tk.Frame(t_head, bg=theme.CARD)
        legend.pack(side="right")
        for text, color in (("作答量", "#C9DBFF"), ("答对数", theme.OK)):
            dot = tk.Canvas(legend, width=10, height=10, bg=theme.CARD,
                            highlightthickness=0)
            dot.create_oval(1, 1, 9, 9, fill=color, outline="")
            dot.pack(side="left", padx=(8, 3))
            tk.Label(legend, text=text, bg=theme.CARD, fg=theme.MUTED,
                     font=theme.FONT_TINY).pack(side="left")
        self.trend = TrendChart(trend_card.body)
        self.trend.pack(fill="both", expand=True, pady=(10, 0))

        mast_card = components.Card(middle, pad=16, radius=16)
        mast_card.grid(row=0, column=1, sticky="nsew")
        tk.Label(mast_card.body, text="掌握程度", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_H2).pack(anchor="w")
        self.mastery = MasteryBar(mast_card.body)
        self.mastery.pack(fill="x", pady=(0, 12))
        self.legend = tk.Frame(mast_card.body, bg=theme.CARD)
        self.legend.pack(fill="both", expand=True)
        self._legend_labels = {}
        for level, name, color in MasteryBar.LEVELS:
            row = tk.Frame(self.legend, bg=theme.CARD)
            row.pack(fill="x", pady=3)
            dot = tk.Canvas(row, width=10, height=10, bg=theme.CARD,
                            highlightthickness=0)
            dot.create_oval(1, 1, 9, 9, fill=color, outline="")
            dot.pack(side="left", padx=(0, 6))
            tk.Label(row, text=name, bg=theme.CARD, fg=theme.TEXT_SOFT,
                     font=theme.FONT_SM).pack(side="left")
            value = tk.Label(row, text="0 题", bg=theme.CARD, fg=theme.MUTED,
                             font=theme.FONT_SM)
            value.pack(side="right")
            self._legend_labels[level] = value

        chapter_card = components.Card(self, pad=16, radius=16)
        chapter_card.pack(fill="x", padx=26, pady=(0, 22))
        c_head = tk.Frame(chapter_card.body, bg=theme.CARD)
        c_head.pack(fill="x")
        tk.Label(c_head, text="章节正确率", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_H2).pack(side="left")
        self.chapters = ChapterChart(chapter_card.body)
        self.chapters.configure(height=170)
        self.chapters.pack(fill="x", pady=(10, 0))

    def _days(self):
        return {"近 7 天": 7, "近 14 天": 14, "近 30 天": 30}.get(
            self.range_box.get(), 14)

    def refresh(self):
        data = stats.overview()
        self.kpi_total.set(data["total"], "共 {} 个科目".format(
            len(db.list_subjects())))
        self.kpi_done.set(data["answered"], "今天已做 {} 题".format(
            data["today_answered"]))
        self.kpi_rate.set(data["accuracy"], "答对 {} 次".format(
            data["correct"]), decimals=1)
        self.kpi_due.set(data["due"], "")

        self.trend.set_data(stats.daily_trend(self._days()))

        counts = stats.mastery_distribution()
        self.mastery.set_data(counts)
        for level, label in self._legend_labels.items():
            label.configure(text="{} 题".format(counts.get(level, 0)))

        self.chapters.set_data(stats.accuracy_by_chapter(limit=6))
