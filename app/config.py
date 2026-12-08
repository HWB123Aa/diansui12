import json
import os
import sys

APP_NAME = "电燧12"
APP_FULL_NAME = "电燧十二·电子信息工程十二科练题系统"
VERSION = "V1.0"
BANK_VERSION = "17"

def _base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BASE_DIR = _base_dir()
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_PATH = os.path.join(BASE_DIR, "user_config.json")

_DEFAULTS = {
    "db_path": "",
    "animation": True,
    "daily_review_limit": 80,
    "bank_version": "",
    "active_profile": "",
}

QTYPE_ORDER = ("single", "multiple", "judge", "blank", "short", "calc", "order")
QTYPE_LABEL = {
    "single": "单选题",
    "multiple": "多选题",
    "judge": "判断题",
    "blank": "填空题",
    "short": "简答题",
    "calc": "计算题",
    "order": "排序题",
}
QTYPE_BY_LABEL = {label: key for key, label in QTYPE_LABEL.items()}
QTYPE_COLOR = {
    "single": "#2563EB",
    "multiple": "#7C3AED",
    "judge": "#0891B2",
    "blank": "#D97706",
    "short": "#059669",
    "calc": "#DC2626",
    "order": "#4B5563",
}
MANUAL_TYPES = ("short", "calc")

def _read_user():
    data = dict(_DEFAULTS)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if isinstance(loaded, dict):
            data.update({k: v for k, v in loaded.items() if k in _DEFAULTS})
    except (OSError, ValueError):
        pass
    return data

_USER = _read_user()
DB_PATH = _USER.get("db_path") or os.path.join(DATA_DIR, "review.db")

def save_user():
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as handle:
            json.dump(_USER, handle, ensure_ascii=False, indent=2)
    except OSError:
        pass

def get_user(key, default=None):
    return _USER.get(key, _DEFAULTS.get(key, default))

def set_user(key, value):
    _USER[key] = value
    save_user()

def set_db_path(path):
    global DB_PATH
    DB_PATH = path
    set_user("db_path", path)

def animation_enabled():
    return bool(_USER.get("animation", True))

def set_animation(flag):
    set_user("animation", bool(flag))

def data_dir():
    return os.path.dirname(DB_PATH) or DATA_DIR

def backup_dir():
    return os.path.join(data_dir(), "backup")

def log_dir():
    return os.path.join(data_dir(), "logs")

def ensure_dirs():
    for path in (data_dir(), backup_dir(), log_dir()):
        os.makedirs(path, exist_ok=True)
