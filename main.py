import os
import traceback
from datetime import datetime
from tkinter import messagebox

from app import applog, bank, config, db

def _log_startup_error(detail):
    try:
        path = os.path.join(config.BASE_DIR, "startup_error.log")
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n[{}]\n{}\n".format(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), detail))
    except Exception:
        pass

def _dpi_aware():

    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

def _install_error_hook(root):
    def report(detail, parent):
        _log_startup_error(detail)
        try:
            messagebox.showerror("程序出错", detail, parent=parent)
        except Exception:
            pass

    applog.install_error_hook(root, report)

def main():
    _dpi_aware()
    config.ensure_dirs()
    applog.setup_logging()
    log = applog.get_logger("main")
    log.info("启动 %s %s，数据库 %s", config.APP_NAME, config.VERSION,
             config.DB_PATH)

    try:
        db.get_conn()

        bank.seed_missing()
        if config.get_user("bank_version", "") != config.BANK_VERSION:
            bank.sync_bank()
            config.set_user("bank_version", config.BANK_VERSION)
        db.init_profiles()
        from app.ui.profile_dialog import choose_profile
        profile = choose_profile(_install_error_hook)
        if not profile:
            db.close_conn()
            log.info("未选择档案，退出")
            return
        db.set_active_profile(profile["id"])
        log.info("进入档案 id=%s", profile["id"])
        from app.ui.main_window import MainWindow
        app = MainWindow()
    except Exception:
        detail = traceback.format_exc()
        log.exception("启动失败")
        _log_startup_error(detail)
        try:
            log_file = applog.log_path() or os.path.join(
                config.BASE_DIR, "startup_error.log")
            messagebox.showerror(
                "启动失败",
                "程序没能启动，详细信息已经写到：\n{}\n\n{}".format(
                    log_file, detail[-800:]),
            )
        except Exception:
            pass
        return

    _install_error_hook(app)
    app.mainloop()
    log.info("程序退出")

if __name__ == "__main__":
    main()
