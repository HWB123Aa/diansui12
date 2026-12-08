import tkinter as tk

try:
    import ctypes
except ImportError:
    ctypes = None

RDW_INVALIDATE = 0x0001
RDW_ERASE = 0x0004
RDW_ALLCHILDREN = 0x0080
RDW_UPDATENOW = 0x0100
GWL_STYLE = -16
WS_MINIMIZEBOX = 0x00020000
SW_RESTORE = 9

def _hwnd(window):
    try:
        return int(window.winfo_id())
    except tk.TclError:
        return 0

def _redraw(user32, hwnd):
    user32.RedrawWindow(ctypes.c_void_p(hwnd), None, None,
                        RDW_INVALIDATE | RDW_ERASE | RDW_ALLCHILDREN | RDW_UPDATENOW)

def guard_restore(window):
    if ctypes is None:
        return
    user32 = ctypes.windll.user32
    hwnd = _hwnd(window)
    if hwnd:
        style = user32.GetWindowLongW(ctypes.c_void_p(hwnd), GWL_STYLE)
        user32.SetWindowLongW(ctypes.c_void_p(hwnd), GWL_STYLE, style | WS_MINIMIZEBOX)

    def on_map(event):
        if event.widget is not window:
            return
        hwnd = _hwnd(window)
        if hwnd:
            style = user32.GetWindowLongW(ctypes.c_void_p(hwnd), GWL_STYLE)
            if not style & WS_MINIMIZEBOX:
                user32.SetWindowLongW(ctypes.c_void_p(hwnd), GWL_STYLE, style | WS_MINIMIZEBOX)
            window.after_idle(lambda: _redraw(user32, hwnd))

    def on_unmap(event):
        if event.widget is not window:
            return

        def check():
            hwnd = _hwnd(window)
            if not hwnd or window.state() != "iconic" or user32.IsIconic(ctypes.c_void_p(hwnd)):
                return
            window.deiconify()
            _redraw(user32, hwnd)

        window.after(150, check)

    window.bind("<Map>", on_map, add="+")
    window.bind("<Unmap>", on_unmap, add="+")

def lock_modal(window):
    if ctypes is None:
        return
    user32 = ctypes.windll.user32
    hwnd = _hwnd(window)
    if not hwnd:
        return
    style = user32.GetWindowLongW(ctypes.c_void_p(hwnd), GWL_STYLE)
    user32.SetWindowLongW(ctypes.c_void_p(hwnd), GWL_STYLE, style & ~WS_MINIMIZEBOX)

    def on_unmap(event):
        if event.widget is not window:
            return

        def bring_back():
            hwnd = _hwnd(window)
            if hwnd and window.state() == "iconic":
                user32.ShowWindow(ctypes.c_void_p(hwnd), SW_RESTORE)
                window.lift()
                _redraw(user32, hwnd)

        window.after(80, bring_back)

    window.bind("<Unmap>", on_unmap, add="+")
