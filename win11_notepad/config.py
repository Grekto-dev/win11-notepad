"""Configuration, recent files, page setup, and session state persistence."""
import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "win11-notepad"
CONFIG_FILE = CONFIG_DIR / "settings.json"
SESSION_FILE = CONFIG_DIR / "session.json"

DEFAULT_SETTINGS = {
    "theme": "system",              # "light", "dark", "system"
    "language": "en",               # "en" | "pt-BR"
    "use_system_title_bar": False,  # False (Win11 CSD) | True (WM title bar)
    "font_family": "Consolas",
    "font_style": "regular",        # "regular", "italic", "bold", "bold_italic"
    "font_size": 11,
    "word_wrap": True,
    "formatting_enabled": True,
    "status_bar_visible": True,
    "open_files_mode": "new_tab",   # "new_tab" | "new_window"
    "startup_mode": "restore",      # "restore" | "new_window"
    "recent_files_enabled": True,
    "spellcheck_enabled": False,
    "recent_files": [],             # list of file paths (max 10)
    "window_width": 1140,
    "window_height": 585,
    "window_maximized": False,
    "find_match_case": False,
    "find_whole_word": False,
    "find_wrap_around": True,
    "page_setup": {
        "paper_size": "A4",
        "orientation": "portrait",  # "portrait" | "landscape"
        "margin_left": 20.0,
        "margin_right": 20.0,
        "margin_top": 25.0,
        "margin_bottom": 25.0,
        "header": "&f",
        "footer": "Página &p",
    },
}


class AppConfig:
    def __init__(self):
        self.data = json.loads(json.dumps(DEFAULT_SETTINGS))
        self.load()

    def load(self):
        try:
            if CONFIG_FILE.exists():
                loaded = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
                for k, v in loaded.items():
                    if k == "page_setup" and isinstance(v, dict):
                        self.data["page_setup"].update(v)
                    elif k in self.data:
                        self.data[k] = v
        except Exception:
            pass

    def save(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            CONFIG_FILE.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, val):
        self.data[key] = val
        self.save()

    def add_recent_file(self, path: str):
        if not self.data.get("recent_files_enabled", True) or not path:
            return
        abspath = os.path.abspath(path)
        rec = [p for p in self.data.get("recent_files", []) if p != abspath]
        rec.insert(0, abspath)
        self.data["recent_files"] = rec[:10]
        self.save()

    def clear_recent_files(self):
        self.data["recent_files"] = []
        self.save()

    def save_session(self, windows_state: list):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            SESSION_FILE.write_text(json.dumps({"windows": windows_state}, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def load_session(self) -> list:
        try:
            if SESSION_FILE.exists():
                data = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
                return data.get("windows", [])
        except Exception:
            pass
        return []
