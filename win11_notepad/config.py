"""Configuration, recent files, page setup, and session state persistence."""
import json
import os
import sys
import threading
from pathlib import Path

from .fileio import write_file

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
        self._session_lock = threading.Lock()
        self._session_seq = 0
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
            write_file(CONFIG_FILE, json.dumps(self.data, indent=2, ensure_ascii=False).encode("utf-8"), sync="never")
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

    def save_session(self, windows_state: list, background: bool = False):
        """Store the open tabs. In the background, an older state never replaces a newer one."""
        self._session_seq += 1
        args = (self._session_seq, SESSION_FILE, windows_state)
        if background:
            threading.Thread(target=self._write_session, args=args, daemon=True).start()
        else:
            self._write_session(*args)

    def _write_session(self, seq: int, path: Path, windows_state: list):
        with self._session_lock:
            if seq != self._session_seq:
                return   # a newer state is on its way
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                # Private: it holds the text of unsaved documents. The file is replaced before
                # waiting for the disk: a crash must not lose text to a busy hard disk.
                data = json.dumps({"windows": windows_state}, ensure_ascii=False).encode("utf-8")
                write_file(path, data, private=True, sync="later")
            except Exception as e:
                print(f"win11-notepad: could not save the session: {e}", file=sys.stderr)

    def load_session(self) -> list:
        try:
            if SESSION_FILE.exists():
                return json.loads(SESSION_FILE.read_text(encoding="utf-8")).get("windows", [])
        except Exception:
            # Keep an unreadable session for manual recovery instead of overwriting it
            try:
                os.replace(SESSION_FILE, SESSION_FILE.with_suffix(".damaged.json"))
            except OSError:
                pass
        return []
