import tkinter as tk
from tkinter import ttk

BG = "#F1F4F9"
SIDEBAR = "#0F1B2D"
SIDEBAR_HOVER = "#1A2C47"
SIDEBAR_ACTIVE = "#22395C"
SIDEBAR_TEXT = "#9FB0C6"

CARD = "#FFFFFF"
BORDER = "#E3E8F1"

TEXT = "#0F172A"
TEXT_SOFT = "#334155"
MUTED = "#6B7A90"

ACCENT = "#2F6BFF"
ACCENT_DARK = "#1E4FD8"
ACCENT_SOFT = "#E9F0FF"
CYAN = "#06A6C4"
CYAN_SOFT = "#E3F7FB"

OK = "#0E9F6E"
OK_SOFT = "#E4F7EF"
BAD = "#DE3F3A"
BAD_SOFT = "#FDEBE9"
WARN = "#C97A15"
WARN_SOFT = "#FCF1DF"

FONT = ("Microsoft YaHei UI", 10)
FONT_SM = ("Microsoft YaHei UI", 9)
FONT_TINY = ("Microsoft YaHei UI", 8)
FONT_BOLD = ("Microsoft YaHei UI", 10, "bold")
FONT_STEM = ("Microsoft YaHei UI", 13)
FONT_H1 = ("Microsoft YaHei UI", 20, "bold")
FONT_H2 = ("Microsoft YaHei UI", 12, "bold")
FONT_NUM = ("Microsoft YaHei UI", 24, "bold")
FONT_BIG = ("Microsoft YaHei UI", 30, "bold")

def apply_style(root):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure("TCombobox", font=FONT, padding=4)
    style.configure("TSpinbox", font=FONT, padding=3)

    style.configure("Treeview", background=CARD, fieldbackground=CARD,
                    foreground=TEXT_SOFT, rowheight=32, font=FONT_SM,
                    borderwidth=0, relief="flat")
    style.configure("Treeview.Heading", background="#F4F7FB", foreground="#4A5A70",
                    font=("Microsoft YaHei UI", 9, "bold"), relief="flat", padding=6)
    style.map("Treeview",
              background=[("selected", ACCENT_SOFT)],
              foreground=[("selected", ACCENT_DARK)])
    style.map("Treeview.Heading", background=[("active", "#EAF0F8")])

    style.configure("Vertical.TScrollbar", background="#D5DDEA",
                    troughcolor="#F4F7FB", borderwidth=0, arrowsize=11,
                    relief="flat")
    style.configure("Horizontal.TScrollbar", background="#D5DDEA",
                    troughcolor="#F4F7FB", borderwidth=0, arrowsize=11,
                    relief="flat")
