import random
import tkinter as tk
from tkinter import ttk

from .. import config
from . import components, theme

def _master_bg(widget):
    try:
        return widget.cget("bg")
    except tk.TclError:
        return theme.CARD

class BasePage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=theme.BG)
        self.app = app

    def refresh(self):
        pass

def page_header(parent, title, subtitle=""):
    row = tk.Frame(parent, bg=theme.BG)
    left = tk.Frame(row, bg=theme.BG)
    left.pack(side="left", anchor="w")
    tk.Label(left, text=title, bg=theme.BG, fg=theme.TEXT,
             font=theme.FONT_H1).pack(anchor="w")
    if subtitle:
        tk.Label(left, text=subtitle, bg=theme.BG, fg=theme.MUTED,
                 font=theme.FONT_SM).pack(anchor="w", pady=(4, 0))
    right = tk.Frame(row, bg=theme.BG)
    right.pack(side="right", anchor="e")
    return row, right

class QuestionView(tk.Frame):
    def __init__(self, master, on_change=None, on_submit=None):
        super().__init__(master, bg=theme.CARD)
        self.on_change = on_change
        self.on_submit = on_submit
        self.question = None
        self.rows = {}
        self._choice = ""
        self._multi = set()
        self._order = []
        self._display_to_orig = {}
        self._last_orders = {}
        self._entry = None
        self._text = None
        self._correct_letters = set()
        self._revealed = False

        self._top_spacer = tk.Frame(self, bg=theme.CARD, height=8)
        self._top_spacer.pack(fill="x")

        self.meta = tk.Frame(self, bg=theme.CARD)
        self.meta.pack(fill="x", padx=26, pady=(6, 6))

        self.stem = tk.Label(self, text="", bg=theme.CARD, fg=theme.TEXT,
                             font=theme.FONT_STEM, anchor="w", justify="left",
                             wraplength=760)
        self.stem.pack(fill="x", padx=26, pady=(0, 14))

        self.body = tk.Frame(self, bg=theme.CARD)
        self.body.pack(fill="x", padx=26)


        self._spacer = tk.Frame(self, bg=theme.CARD)
        self._spacer.pack(fill="both", expand=True)

        self.banner = tk.Frame(self, bg=theme.CARD)
        self.banner_label = tk.Label(self.banner, text="", bg=theme.CARD,
                                     fg=theme.TEXT, font=theme.FONT,
                                     anchor="w", justify="left", wraplength=740)
        self.banner_label.pack(fill="x", padx=14, pady=10)

        self.bind("<Configure>", self._resize)

        self.winfo_toplevel().bind_all("<Key>", self._on_key, add="+")

    def _on_key(self, event):
        try:
            if self._revealed or not self.winfo_ismapped() or not self.question:
                return
        except tk.TclError:
            return

        try:
            if event.widget.winfo_toplevel() is not self.winfo_toplevel():
                return
        except tk.TclError:
            return
        key = event.keysym.lower()
        focus = self.focus_get()
        if isinstance(focus, (tk.Text, ttk.Combobox, tk.Button,
                              ttk.Button, tk.Checkbutton)):
            return
        if isinstance(focus, (tk.Entry, ttk.Entry)):
            if key in ("return", "kp_enter") and self.on_submit:
                self.on_submit()
                return "break"
            return
        qtype = self.question.get("qtype")
        if key in ("return", "kp_enter"):
            if self.on_submit:
                self.on_submit()
                return "break"
            return
        if qtype not in ("single", "multiple", "judge"):
            return
        idx = None
        if len(key) == 1 and key in "123456":
            idx = "123456".index(key)
        elif key.startswith("kp_") and key[3:] in ("1", "2", "3", "4", "5", "6"):
            idx = "123456".index(key[3:])
        elif len(key) == 1 and key in "abcdef":
            idx = "abcdef".index(key)
        if idx is None:
            return
        if qtype == "judge":
            letter = "对" if idx == 0 else ("错" if idx == 1 else None)
        else:
            letter = chr(ord("A") + idx)
        if letter and letter in self.rows:
            self._pick(letter)
            return "break"

    def _resize(self, event=None):
        width = self.winfo_width()
        if width > 200:
            self.stem.configure(wraplength=max(300, width - 60))
            self.banner_label.configure(wraplength=max(300, width - 70))

    def load(self, question):
        self.question = question
        self._choice = ""
        self._multi = set()
        self._order = []
        self._entry = None
        self._text = None
        self._revealed = False
        self.rows = {}
        self._display_to_orig = {}
        self._correct_letters = set(
            ch for ch in (question.get("answer") or "").upper() if "A" <= ch <= "F"
        )
        for child in self.body.winfo_children():
            child.destroy()
        for child in self.meta.winfo_children():
            child.destroy()
        self.banner.pack_forget()

        qtype = question.get("qtype") or "single"
        if qtype == "judge":
            self._correct_letters = {(question.get("answer") or "").strip()[:1]}
        color = config.QTYPE_COLOR.get(qtype, theme.ACCENT)
        components.Pill(self.meta, config.QTYPE_LABEL.get(qtype, qtype),
                        fg="#FFFFFF", bg=color).pack(side="left")
        info = "{} · {}".format(question.get("subject_name") or "未分类",
                                question.get("chapter_name") or "未分类")
        tk.Label(self.meta, text=info, bg=theme.CARD, fg=theme.MUTED,
                 font=theme.FONT_SM).pack(side="left", padx=10)
        if question.get("tags"):
            tk.Label(self.meta, text=question["tags"], bg=theme.CARD,
                     fg=theme.MUTED, font=theme.FONT_SM).pack(side="left", padx=4)

        self.stem.configure(text=question.get("stem") or "")
        options = question.get("options") or []

        if qtype == "single":
            self._build_options(options, multi=False)
        elif qtype == "multiple":
            self._build_options(options, multi=True)
        elif qtype == "judge":
            self._build_options(["正确", "错误"], multi=False, values=["对", "错"])
        elif qtype == "order":
            self._build_order(options)
        elif qtype == "blank":
            self._build_blank()
        else:
            self._build_text()
        try:
            self.focus_set()
        except tk.TclError:
            pass

    def _build_options(self, options, multi=False, values=None):
        options = list(options)
        order = list(range(len(options)))
        if not values:
            random.shuffle(order)
            qid = self.question.get("id")

            if len(order) > 1 and order == self._last_orders.get(qid):
                order = order[1:] + order[:1]
            self._last_orders[qid] = list(order)
        self._display_to_orig = {}
        for pos, idx in enumerate(order):
            if values:
                letter = orig = values[idx]
                prefix = ""
            else:
                letter = chr(ord("A") + pos)
                orig = chr(ord("A") + idx)
                prefix = "{}. ".format(letter)
            row = components.OptionRow(self.body, letter, prefix + options[idx],
                                       on_click=self._pick, multi=multi)
            row.pack(fill="x", pady=4)
            self.rows[letter] = row
            self._display_to_orig[letter] = orig

    def _build_order(self, options):
        answer = [ord(ch) - ord("A") for ch in (self.question.get("answer") or "").upper()
                  if "A" <= ch <= "F"]
        order = list(range(len(options)))
        for _ in range(12):
            random.shuffle(order)

            if len(answer) != len(order) or order != answer:
                break
        self._order = order
        self._order_holder = tk.Frame(self.body, bg=theme.CARD)
        self._order_holder.pack(fill="both", expand=True)
        self._render_order(options)

    def _render_order(self, options=None):
        options = options or self.question.get("options") or []
        for child in self._order_holder.winfo_children():
            child.destroy()
        self.rows = {}
        for pos, idx in enumerate(self._order):
            letter = chr(ord("A") + idx)
            row = tk.Frame(self._order_holder, bg=theme.CARD,
                           highlightthickness=1, highlightbackground=theme.BORDER)
            row.pack(fill="x", pady=3)
            badge = tk.Label(row, text=str(pos + 1), bg=theme.ACCENT_SOFT,
                             fg=theme.ACCENT_DARK, font=theme.FONT_SM,
                             width=3, pady=6)
            badge.pack(side="left", padx=(8, 0), pady=6)
            tk.Label(row, text="{}. {}".format(letter, options[idx]), bg=theme.CARD,
                     fg=theme.TEXT, font=theme.FONT, anchor="w", justify="left",
                     wraplength=560).pack(side="left", fill="x", expand=True,
                                          padx=10, pady=8)
            up = tk.Label(row, text="↑", bg="#EDF2F9", fg=theme.TEXT_SOFT,
                          font=theme.FONT, width=3, cursor="hand2", pady=4)
            up.pack(side="left", padx=1)
            down = tk.Label(row, text="↓", bg="#EDF2F9", fg=theme.TEXT_SOFT,
                            font=theme.FONT, width=3, cursor="hand2", pady=4)
            down.pack(side="left", padx=(1, 8))
            if pos == 0:
                up.configure(fg="#C3CEDD", cursor="arrow")
                up.unbind("<Button-1>")
            else:
                up.bind("<Button-1>", lambda e, p=pos: self._move(p, -1))
            if pos == len(self._order) - 1:
                down.configure(fg="#C3CEDD", cursor="arrow")
                down.unbind("<Button-1>")
            else:
                down.bind("<Button-1>", lambda e, p=pos: self._move(p, 1))
            self.rows[letter] = row

    def _move(self, pos, delta):
        if self._revealed:
            return
        target = pos + delta
        if 0 <= target < len(self._order):
            self._order[pos], self._order[target] = self._order[target], self._order[pos]
            self._render_order()
            if self.on_change:
                self.on_change()

    def _build_blank(self):
        self._entry = tk.Entry(self.body, font=theme.FONT, relief="flat",
                               bg="#F5F8FC", fg=theme.TEXT,
                               highlightthickness=1, highlightbackground=theme.BORDER,
                               highlightcolor=theme.ACCENT)
        self._entry.pack(fill="x", pady=6, ipady=9)
        self._entry.bind("<KeyRelease>", lambda e: self.on_change and self.on_change())

    def _build_text(self):
        self._text = tk.Text(self.body, height=8, font=theme.FONT, wrap="word",
                             relief="flat", bg="#F5F8FC", fg=theme.TEXT,
                             highlightthickness=1, highlightbackground=theme.BORDER,
                             highlightcolor=theme.ACCENT, padx=10, pady=8)
        self._text.pack(fill="both", expand=True, pady=6)
        self._text.bind("<KeyRelease>", lambda e: self.on_change and self.on_change())

    def _pick(self, letter):
        if self._revealed:
            return
        qtype = self.question.get("qtype")
        orig = self._display_to_orig.get(letter, letter)
        if qtype == "multiple":
            if orig in self._multi:
                self._multi.discard(orig)
            else:
                self._multi.add(orig)
            for key, row in self.rows.items():
                row.set_state("selected"
                              if self._display_to_orig.get(key, key) in self._multi
                              else "idle")
        else:
            self._choice = orig
            for key, row in self.rows.items():
                row.set_state("selected"
                              if self._display_to_orig.get(key, key) == orig
                              else "idle")
        if self.on_change:
            self.on_change()

    def get_answer(self):
        qtype = self.question.get("qtype") if self.question else "single"
        if qtype == "multiple":
            return "".join(sorted(self._multi))
        if qtype == "order":
            return "".join(chr(ord("A") + idx) for idx in self._order)
        if qtype == "blank":
            return self._entry.get() if self._entry else ""
        if qtype in ("short", "calc"):
            return self._text.get("1.0", "end").strip() if self._text else ""
        return self._choice

    def reveal(self, is_correct, correct_text, analysis=""):
        self._revealed = True
        qtype = self.question.get("qtype")
        if qtype in ("single", "multiple", "judge"):
            for letter, row in self.rows.items():
                orig = self._display_to_orig.get(letter, letter)
                if orig in self._correct_letters:
                    row.set_state("correct")
                elif orig == self._choice or orig in self._multi:
                    row.set_state("wrong")
                else:
                    row.set_state("muted")
            if qtype in ("single", "multiple"):
                options = self.question.get("options") or []
                parts = []
                for letter in sorted(self._display_to_orig):
                    orig = self._display_to_orig[letter]
                    if orig in self._correct_letters:
                        idx = ord(orig) - ord("A")
                        text = options[idx] if 0 <= idx < len(options) else orig
                        parts.append("{}. {}".format(letter, text))
                if parts:
                    correct_text = "；".join(parts)
        elif qtype == "order":
            correct = [ch for ch in (self.question.get("answer") or "").upper()
                       if "A" <= ch <= "F"]
            for pos, idx in enumerate(self._order):
                letter = chr(ord("A") + idx)
                row = self.rows.get(letter)
                if row is None:
                    continue
                ok = pos < len(correct) and correct[pos] == letter
                row.configure(highlightbackground=theme.OK if ok else theme.BAD,
                              highlightthickness=2)
                row.configure(bg=theme.OK_SOFT if ok else theme.BAD_SOFT)
                for child in row.winfo_children():
                    try:
                        child.configure(bg=theme.OK_SOFT if ok else theme.BAD_SOFT)
                    except tk.TclError:
                        pass
        if self._entry is not None:
            self._entry.configure(state="disabled", disabledbackground="#F1F4F9")
        if self._text is not None:
            self._text.configure(state="disabled")

        if is_correct is None:
            bg, fg, head = theme.ACCENT_SOFT, theme.ACCENT_DARK, "参考答案"
        elif is_correct:
            bg, fg, head = theme.OK_SOFT, theme.OK, "回答正确"
        else:
            bg, fg, head = theme.BAD_SOFT, theme.BAD, "回答错误"
        if qtype == "judge":
            text = "{}，正确答案是「{}」".format(head, correct_text)
        elif correct_text:
            text = "{}：{}".format(head, correct_text)
        else:
            text = head
        if analysis:
            text += "\n解析：" + analysis
        self.banner.configure(bg=bg)
        self.banner_label.configure(text=text, bg=bg, fg=fg)
        self.banner.pack(fill="x", padx=26, pady=(10, 4), before=self._spacer)

    def mark_self(self, ok):
        bg = theme.OK_SOFT if ok else theme.BAD_SOFT
        fg = theme.OK if ok else theme.BAD
        current = self.banner_label.cget("text")
        head = "自评：掌握" if ok else "自评：没掌握"
        self.banner.configure(bg=bg)
        self.banner_label.configure(text=head + "\n" + current, bg=bg, fg=fg)

    def focus_answer(self):
        if self._entry is not None:
            self._entry.focus_set()
        elif self._text is not None:
            self._text.focus_set()
