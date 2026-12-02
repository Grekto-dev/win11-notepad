"""Gtk.Application entry point, file opening, CLI flags, and session restoration."""
import os
import sys
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gio, GLib, Gtk

from . import APP_ID, APP_TITLE
from .config import AppConfig
from .document import DocumentTab, detect_encoding_and_eol
from . import markdown_engine as md
from .window import NotepadWindow


class NotepadApp(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.HANDLES_OPEN | Gio.ApplicationFlags.HANDLES_COMMAND_LINE | Gio.ApplicationFlags.NON_UNIQUE,
        )
        GLib.set_prgname("win11-notepad")
        GLib.set_application_name(APP_TITLE)
        self.config = AppConfig()
        self.notepad_windows = []
        self.add_main_option("settings", ord("s"), GLib.OptionFlags.NONE, GLib.OptionArg.NONE, "Open Settings", None)

    def do_command_line(self, command_line):
        opts = command_line.get_options_dict()
        args = command_line.get_arguments()[1:]
        files = [command_line.create_file_for_arg(a) for a in args if not a.startswith("-")]
        if files:
            self.do_open(files, len(files), "")
        else:
            self.do_activate()
        if opts.contains("settings") and self.notepad_windows:
            self.notepad_windows[-1].open_settings()
        return 0

    def do_activate(self):
        if self.notepad_windows:
            self.notepad_windows[-1].present()
            return
        if self.config.get("startup_mode", "restore") == "restore":
            saved = self.config.load_session()
            if saved:
                for wstate in saved:
                    tabs = []
                    for td in wstate.get("tabs", []):
                        fp = td.get("file_path")
                        mode = td.get("mode", "plain")
                        if fp and os.path.exists(fp) and not td.get("modified", False):
                            try:
                                raw = open(fp, "rb").read()
                                txt, enc, eol = detect_encoding_and_eol(raw)
                                tab = DocumentTab(text="" if mode == "markdown_formatted" else txt, file_path=fp, mode=mode, word_wrap=td.get("word_wrap", True))
                                tab.encoding = enc
                                tab.line_ending = eol
                                if mode == "markdown_formatted":
                                    md.load_markdown_into_formatted_buffer(tab.buf, txt)
                                tab.mark_saved(fp)
                            except Exception:
                                tab = DocumentTab(text=td.get("text", ""), file_path=fp, mode=mode, word_wrap=td.get("word_wrap", True))
                        else:
                            tab = DocumentTab(text=td.get("text", ""), file_path=fp, mode=mode, word_wrap=td.get("word_wrap", True))
                            tab.encoding = td.get("encoding", "UTF-8")
                            tab.line_ending = td.get("line_ending", "CRLF")
                            tab.modified = bool(td.get("modified", False))
                        tab.zoom = int(td.get("zoom", 100))
                        tabs.append(tab)
                    if tabs:
                        win = self.open_new_window(tabs)
                        win.select_tab(min(int(wstate.get("active_idx", 0)), len(tabs) - 1))
                if self.notepad_windows:
                    return
        self.open_new_window()

    def do_open(self, files, n_files, hint):
        win = self.notepad_windows[-1] if self.notepad_windows else self.open_new_window()
        for f in files:
            p = f.get_path()
            if p:
                win.open_path(p)
        win.present()

    def open_new_window(self, initial_tabs=None) -> NotepadWindow:
        win = NotepadWindow(self, self.config, initial_tabs=initial_tabs)
        self.notepad_windows.append(win)
        win.connect("destroy", self._on_win_destroy)
        return win

    def _on_win_destroy(self, win):
        if win in self.notepad_windows:
            self.notepad_windows.remove(win)
        if not self.notepad_windows:
            self.quit()

    def persist_all_sessions(self):
        if self.config.get("startup_mode", "restore") == "restore":
            states = [w.export_session_state() for w in self.notepad_windows if w.tabs]
            self.config.save_session(states)

    def quit_all(self):
        self.persist_all_sessions()
        for w in list(self.notepad_windows):
            w.request_close_window()


def main(argv=None):
    app = NotepadApp()
    return app.run(argv if argv is not None else sys.argv)
