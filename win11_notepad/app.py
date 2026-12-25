"""Gtk.Application entry point, file opening, CLI flags, and session restoration."""
import os
import signal
import sys
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gio, GLib, Gtk

from . import APP_ID, APP_TITLE
from .config import AppConfig
from .document import DocumentTab, ENCODINGS, LINE_ENDINGS, read_document
from .window import NotepadWindow


class NotepadApp(Gtk.Application):
    def __init__(self, flags=None, application_id: str = APP_ID):
        if flags is None:
            flags = Gio.ApplicationFlags.HANDLES_OPEN | Gio.ApplicationFlags.HANDLES_COMMAND_LINE
            try:
                Gio.bus_get_sync(Gio.BusType.SESSION, None)
            except Exception:
                flags |= Gio.ApplicationFlags.NON_UNIQUE
        super().__init__(application_id=application_id, flags=flags)
        GLib.set_prgname("win11-notepad")
        if GLib.get_application_name() != APP_TITLE:
            GLib.set_application_name(APP_TITLE)
        self.config = AppConfig()
        self.notepad_windows = []
        self._session_timer = 0
        self._session_delay = 1500      # ms; grows when the open documents are large
        self._session_final = False     # the last window already stored its session
        self.add_main_option("settings", ord("s"), GLib.OptionFlags.NONE, GLib.OptionArg.NONE, "Open Settings", None)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        # Logging out or shutting down must not cost the text typed since the last autosave
        for sig in (signal.SIGTERM, signal.SIGHUP):
            GLib.unix_signal_add(GLib.PRIORITY_HIGH, sig, self._on_terminate)

    def _on_terminate(self):
        self.save_live_session()
        self._session_final = True
        self.quit()
        return False

    def do_command_line(self, command_line):
        opts = command_line.get_options_dict()
        args = command_line.get_arguments()[1:]
        files = [command_line.create_file_for_arg(a) for a in args if not a.startswith("-")]
        if files:
            self.do_open(files, len(files), "")
        elif opts.contains("settings") and self.notepad_windows:
            self.notepad_windows[-1].present()
        else:
            self.do_activate()
        if opts.contains("settings") and self.notepad_windows:
            self.notepad_windows[-1].open_settings()
        return 0

    def do_activate(self):
        if self.notepad_windows:
            # New autonomous window when already running always starts clean with an empty document
            win = self.open_new_window()
            win.present()
            return
        self._open_first_windows()

    def _open_first_windows(self):
        """Bring back the previous session, or start with an empty document."""
        everything = self.config.get("startup_mode", "restore") == "restore"
        for wstate in self.config.load_session():
            restored = {}
            for i, td in enumerate(wstate.get("tabs", [])):
                # Without session restore, only unsaved work left by a crash comes back
                if everything or td.get("modified"):
                    tab = self._restore_tab(td)
                    if tab:
                        restored[i] = tab
            if restored:
                win = self.open_new_window(list(restored.values()))
                active = wstate.get("active_idx", 0)
                win.select_tab(list(restored).index(active) if active in restored else 0)
        if not self.notepad_windows:
            self.open_new_window()

    @staticmethod
    def _restore_tab(td: dict):
        path = td.get("file_path")
        text = td.get("text") or ""
        mode = td.get("mode", "plain")
        disk = None
        if path:
            try:
                disk = read_document(path)
            except OSError:
                pass
        unsaved = bool(td.get("modified")) or not path
        if not unsaved and disk is None:
            return None   # the file is gone and there was nothing unsaved in it

        tab = DocumentTab(file_path=path, word_wrap=bool(td.get("word_wrap", True)))
        if unsaved:
            if td.get("encoding") in [e[0] for e in ENCODINGS]:
                tab.encoding = td["encoding"]
            if td.get("line_ending") in LINE_ENDINGS:
                tab.line_ending = td["line_ending"]
            tab.load_source(text, mode)
            if path:
                sig = tuple(td.get("disk_sig") or ()) or None
                if disk and (sig is None or sig == disk[3]):
                    tab.set_saved_state(*disk)
                else:
                    # Changed or deleted meanwhile: the window asks what to do
                    tab.forget_saved_state(sig if disk else None)
        else:
            disk_text, tab.encoding, tab.line_ending, sig = disk
            tab.load_source(disk_text, mode, strict=True)
            tab.mark_saved(path, sig)
        try:
            tab.zoom = max(10, min(500, int(td.get("zoom", 100))))
        except (TypeError, ValueError):
            pass
        return tab

    def do_open(self, files, n_files, hint):
        if not self.notepad_windows:
            self._open_first_windows()
        win = self.notepad_windows[-1]
        for f in files:
            p = f.get_path()
            if p:
                win = win.open_path(p)
        win.present()

    def open_new_window(self, initial_tabs=None) -> NotepadWindow:
        win = NotepadWindow(self, self.config, initial_tabs=initial_tabs)
        self.notepad_windows.append(win)
        win.connect("destroy", self._on_win_destroy)
        self._session_final = False
        self.schedule_session_save()
        return win

    def _on_win_destroy(self, win):
        if win in self.notepad_windows:
            self.notepad_windows.remove(win)
        if self.notepad_windows:
            self.save_live_session()   # the closed tabs must not come back
            return
        if not self._session_final:
            self.save_live_session()
        self._cancel_session_timer()
        self.quit()

    # ---------------- Session storage ----------------
    def schedule_session_save(self):
        """Autosave: a crash or power cut loses at most the last moments of typing."""
        if not self._session_timer:
            self._session_timer = GLib.timeout_add(self._session_delay, self._autosave_session)

    def _autosave_session(self):
        self._session_timer = 0
        start = GLib.get_monotonic_time()
        self.config.save_session(self._session_state(), background=True)
        # Spend at most about 5% of the time on it, whatever the size of the documents
        cost_ms = (GLib.get_monotonic_time() - start) / 1000
        self._session_delay = int(max(1500, min(30000, cost_ms * 20)))
        return False

    def _cancel_session_timer(self):
        if self._session_timer:
            GLib.source_remove(self._session_timer)
            self._session_timer = 0

    def _session_state(self) -> list:
        return [w.export_session_state() for w in self.notepad_windows if w.tabs]

    def save_live_session(self):
        self._cancel_session_timer()
        self.config.save_session(self._session_state())

    def persist_session_for(self, win: NotepadWindow):
        """Store the session of the last window as it closes."""
        self._cancel_session_timer()
        self.config.save_session([win.export_session_state()] if win.tabs else [])
        self._session_final = True

    def quit_all(self):
        wins = list(self.notepad_windows)
        if not wins:
            return
        if len(wins) == 1:
            wins[0].request_close_window()
            return

        def _next():
            if self.notepad_windows:
                w = self.notepad_windows[0]
                w.request_close_window(on_closed=_next if len(self.notepad_windows) > 1 else None)

        _next()


def main(argv=None):
    app = NotepadApp()
    return app.run(argv if argv is not None else sys.argv)
