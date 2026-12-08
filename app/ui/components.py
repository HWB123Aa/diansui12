import tkinter as tk

from .. import config
from . import theme

def shade(color, factor):
    color = color.lstrip("#")
    r, g, b = int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
    r = max(0, min(255, int(r * factor)))
    g = max(0, min(255, int(g * factor)))
    b = max(0, min(255, int(b * factor)))
    return "#{:02X}{:02X}{:02X}".format(r, g, b)

def round_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
    radius = max(0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + radius, y1, x2 - radius, y1, x2 - radius, y1, x2, y1,
        x2, y1 + radius, x2, y1 + radius, x2, y2 - radius,
        x2, y2 - radius, x2, y2, x2 - radius, y2,
        x2 - radius, y2, x1 + radius, y2, x1 + radius, y2, x1, y2,
        x1, y2 - radius, x1, y2 - radius, x1, y1 + radius,
        x1, y1 + radius, x1, y1, x1 + radius, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)

def ease_out(t):
    return 1 - (1 - t) ** 3

def animate(widget, duration, on_frame, on_done=None, interval=16):
    if not config.animation_enabled():
        on_frame(1.0)
        if on_done:
            on_done()
        return
    steps = max(1, int(duration / interval))
    state = {"i": 0}

    def tick():
        state["i"] += 1
        ratio = min(1.0, state["i"] / steps)
        on_frame(ease_out(ratio))
        if ratio < 1.0 and widget.winfo_exists():
            widget.after(interval, tick)
        elif on_done and widget.winfo_exists():
            on_done()

    tick()

class Card(tk.Frame):
    def __init__(self, master, pad=18, radius=16, bg=theme.CARD,
                 border=theme.BORDER, shadow=True, outer=None):
        outer = outer or _master_bg(master)
        super().__init__(master, bg=outer, bd=0, highlightthickness=0)
        self.pad = pad
        self.radius = radius
        self.bg = bg
        self.border = border
        self.shadow = shadow

        self.canvas = tk.Canvas(self, bg=outer, highlightthickness=0, bd=0)
        self.canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.body = tk.Frame(self, bg=bg, bd=0, highlightthickness=0)
        self.body.pack(fill="both", expand=True, padx=pad, pady=pad)
        self.bind("<Configure>", self._redraw)

    def _redraw(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 6 or h < 6:
            return
        c = self.canvas
        c.delete("all")
        if self.shadow:
            round_rect(c, 2, 4, w - 2, h - 1, self.radius,
                       fill="#E7EDF6", outline="")
        round_rect(c, 1, 1, w - 2, h - 3, self.radius,
                   fill=self.bg, outline=self.border, width=1)

        try:
            self.tk.call("lower", c._w)
        except tk.TclError:
            pass

def _master_bg(widget):
    try:
        return widget.cget("bg")
    except tk.TclError:
        return theme.BG

_BUTTON_KINDS = {
    "primary": (theme.ACCENT, "#FFFFFF"),
    "success": (theme.OK, "#FFFFFF"),
    "danger": (theme.BAD, "#FFFFFF"),
    "ghost": ("#EDF2F9", theme.TEXT_SOFT),
    "soft": (theme.ACCENT_SOFT, theme.ACCENT_DARK),
}

class RoundButton(tk.Canvas):
    def __init__(self, master, text, command=None, kind="primary",
                 width=None, height=36, radius=10, bg=None, font=None):
        self.fill, self.fore = _BUTTON_KINDS.get(kind, _BUTTON_KINDS["primary"])
        bg = bg or _master_bg(master)
        width = width or (len(text) * 15 + 34)
        super().__init__(master, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self._text = text
        self._command = command
        self._radius = radius
        self._hover = False
        self._pressed = False
        self._font = font or theme.FONT
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4:
            return
        self.delete("all")
        fill = self.fill
        if self._hover:
            fill = shade(fill, 1.08) if fill != "#EDF2F9" else "#E2E9F3"
        round_rect(self, 1, 1, w - 1, h - 1, self._radius, fill=fill, outline="")
        self.create_text(w / 2, h / 2 - 1, text=self._text,
                         fill=self.fore, font=self._font)

    def set_text(self, text):
        if text == self._text:
            return
        self._text = text
        self.configure(width=len(text) * 15 + 34)
        self._draw()

    def _on_enter(self, _event):
        self._hover = True
        self._draw()

    def _on_leave(self, _event):
        self._hover = False
        self._draw()

    def _on_press(self, _event):
        self._pressed = True
        self.move("all", 0, 1)

    def _on_release(self, event):
        was_pressed = self._pressed
        self._pressed = False
        self._draw()
        if (was_pressed and 0 <= event.x <= self.winfo_width()
                and 0 <= event.y <= self.winfo_height()):
            if self._command:
                self._command()

class Pill(tk.Canvas):
    def __init__(self, master, text, fg=theme.ACCENT, bg=theme.ACCENT_SOFT,
                 height=22, pad=9, bg_color=None, font=None):
        bg_color = bg_color or _master_bg(master)
        width = len(text) * 12 + pad * 2
        super().__init__(master, width=width, height=height, bg=bg_color,
                         highlightthickness=0, bd=0)
        round_rect(self, 0.5, 0.5, width - 0.5, height - 0.5, height / 2,
                   fill=bg, outline="")
        self.create_text(width / 2, height / 2 - 1, text=text, fill=fg,
                         font=font or theme.FONT_SM)

class ProgressBar(tk.Canvas):
    def __init__(self, master, height=8, bg=None, color=theme.ACCENT,
                 track="#E8EDF5", radius=None):
        bg = bg or _master_bg(master)
        super().__init__(master, height=height, bg=bg,
                         highlightthickness=0, bd=0)
        self._color = color
        self._track = track
        self._radius = radius if radius is not None else height / 2
        self._value = 0.0
        self.bind("<Configure>", lambda e: self._draw(self._value))
        self.bind("<Expose>", lambda e: self._draw(self._value))

    def _draw(self, value):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4:
            return
        self.delete("all")
        round_rect(self, 0, 0, w, h, self._radius, fill=self._track, outline="")
        width = max(0, min(1.0, value)) * w
        if width > 2:
            round_rect(self, 0, 0, max(width, h), h, self._radius,
                       fill=self._color, outline="")

    def set(self, value, animate_it=True):
        value = max(0.0, min(1.0, value))
        if not animate_it:
            self._value = value
            self._draw(value)
            return
        start = self._value
        self._value = value

        def frame(t):
            self._draw(start + (value - start) * t)

        animate(self, 420, frame)

class Ring(tk.Canvas):
    def __init__(self, master, size=132, thickness=13, bg=None,
                 color=theme.ACCENT, track="#E8EDF5"):
        bg = bg or _master_bg(master)
        super().__init__(master, width=size, height=size, bg=bg,
                         highlightthickness=0, bd=0)
        self._size = size
        self._thickness = thickness
        self._color = color
        self._track = track
        self._value = 0.0
        self._label = "0%"
        self._sub = ""
        self.bind("<Configure>", lambda e: self._draw(self._value))

    def _draw(self, value):
        s = self._size
        self.delete("all")
        pad = self._thickness / 2 + 2
        box = (pad, pad, s - pad, s - pad)
        self.create_oval(*box, outline=self._track, width=self._thickness)
        extent = -359.9 * max(0.0, min(1.0, value))
        if abs(extent) > 0.1:
            self.create_arc(*box, start=90, extent=extent, style="arc",
                            outline=self._color, width=self._thickness)
        self.create_text(s / 2, s / 2 - 6, text=self._label, fill=theme.TEXT,
                         font=theme.FONT_H2)
        if self._sub:
            self.create_text(s / 2, s / 2 + 16, text=self._sub, fill=theme.MUTED,
                             font=theme.FONT_TINY)

    def set(self, value, label=None, sub=None, animate_it=True):
        value = max(0.0, min(1.0, value))
        self._label = label if label is not None else "{}%".format(int(value * 100))
        self._sub = sub if sub is not None else self._sub
        if not animate_it:
            self._value = value
            self._draw(value)
            return
        start = self._value
        self._value = value

        def frame(t):
            self._draw(start + (value - start) * t)

        animate(self, 650, frame)

class OptionRow(tk.Frame):
    def __init__(self, master, letter, text, on_click=None, multi=False,
                 wraplength=720):
        super().__init__(master, bg=theme.CARD, cursor="hand2",
                         highlightthickness=1, highlightbackground=theme.BORDER,
                         highlightcolor=theme.BORDER)
        self.letter = letter
        self.multi = multi
        self.on_click = on_click
        self.state = "idle"

        self.canvas = tk.Canvas(self, width=24, height=24, bg=theme.CARD,
                                highlightthickness=0, bd=0)
        self.canvas.pack(side="left", padx=(14, 10), pady=10)
        self.label = tk.Label(self, text=text, bg=theme.CARD, fg=theme.TEXT,
                              font=theme.FONT, anchor="w", justify="left",
                              wraplength=wraplength)
        self.label.pack(side="left", fill="x", expand=True, padx=(0, 14), pady=10)

        for widget in (self, self.canvas, self.label):
            widget.bind("<Button-1>", self._click)
            widget.bind("<Enter>", self._enter)
            widget.bind("<Leave>", self._leave)

        self._paint()

    def _click(self, _event):
        if self.on_click:
            self.on_click(self.letter)

    def _enter(self, _event):
        if self.state in ("idle", "selected"):
            self.configure(highlightbackground="#B9CBEA")
            self._set_bg("#F7FAFF")

    def _leave(self, _event):
        self._set_bg(self._bg_for(self.state))
        self.configure(highlightbackground=self._border_for(self.state))
        self._paint()

    def _bg_for(self, state):
        return {
            "selected": "#F5F9FF",
            "correct": theme.OK_SOFT,
            "wrong": theme.BAD_SOFT,
            "muted": "#FAFBFD",
        }.get(state, theme.CARD)

    def _set_bg(self, color):
        self.configure(bg=color)
        self.canvas.configure(bg=color)
        self.label.configure(bg=color)

    def _border_for(self, state):
        return {
            "idle": theme.BORDER,
            "selected": theme.ACCENT,
            "correct": theme.OK,
            "wrong": theme.BAD,
            "muted": theme.BORDER,
        }.get(state, theme.BORDER)

    def set_state(self, state):
        self.state = state
        self.configure(highlightthickness=2 if state in ("selected", "correct", "wrong") else 1)
        self.configure(highlightbackground=self._border_for(state))
        self._set_bg(self._bg_for(state))
        self._paint()

    def _paint(self):
        c = self.canvas
        c.delete("all")
        state = self.state
        if self.multi:
            shape = c.create_rectangle
            box = (4, 4, 20, 20)
        else:
            shape = c.create_oval
            box = (2, 2, 22, 22)
        if state in ("idle", "muted"):
            shape(*box, outline="#C3CEDD", width=2)
            return
        if state == "selected":
            shape(*box, fill=theme.ACCENT, outline=theme.ACCENT)
        elif state == "correct":
            shape(*box, fill=theme.OK, outline=theme.OK)
        else:
            shape(*box, fill=theme.BAD, outline=theme.BAD)
            c.create_line(8, 8, 16, 16, fill="#FFFFFF", width=2)
            c.create_line(16, 8, 8, 16, fill="#FFFFFF", width=2)
            return
        if self.multi:
            c.create_line(8, 12, 11, 15, 16, 8, fill="#FFFFFF", width=2,
                          capstyle="round", joinstyle="round")
        elif state == "selected":
            c.create_oval(9, 9, 15, 15, fill="#FFFFFF", outline="")
        else:
            c.create_line(7, 12, 11, 16, 17, 8, fill="#FFFFFF", width=2,
                          capstyle="round", joinstyle="round")
