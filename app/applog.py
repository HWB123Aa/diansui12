import logging
import os
import sys
import tempfile
import traceback
from logging.handlers import RotatingFileHandler

from . import config

_LOGGER_NAME = "diansui12"
_log_path = ""
_configured = False

def _fallback_path():
    return os.path.join(tempfile.gettempdir(), "diansui12_app.log")

def setup_logging():
    global _configured, _log_path
    if _configured:
        return _log_path

    path = os.path.join(config.log_dir(), "app.log")
    handler = None
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        handler = RotatingFileHandler(
            path, maxBytes=1000000, backupCount=3, encoding="utf-8")
    except OSError:
        path = _fallback_path()
        try:
            handler = RotatingFileHandler(
                path, maxBytes=1000000, backupCount=3, encoding="utf-8")
        except OSError:
            path = ""

    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if handler is not None:
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
        logger.addHandler(handler)
    else:
        logger.addHandler(logging.NullHandler())

    _log_path = path
    _configured = True
    return path

def get_logger(name=""):
    setup_logging()
    if name:
        return logging.getLogger("{}.{}".format(_LOGGER_NAME, name))
    return logging.getLogger(_LOGGER_NAME)

def log_dir():
    setup_logging()
    return os.path.dirname(_log_path) if _log_path else config.log_dir()

def log_path():
    setup_logging()
    return _log_path

def install_error_hook(root, report):

    def handler(exc_type, exc_value, exc_tb):
        detail = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        get_logger("main").error("未捕获异常\n%s", detail)
        report(detail, root)

    root.report_callback_exception = handler
    sys.excepthook = handler
