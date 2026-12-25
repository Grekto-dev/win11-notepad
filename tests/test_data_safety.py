"""The user's text must survive: saving, crashes, encodings, Markdown and other programs."""
import json
import os
import random
import stat
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gio, GLib, Gtk

from win11_notepad import config as cfg_mod
from win11_notepad import fileio
from win11_notepad import markdown_engine as md
from win11_notepad.app import NotepadApp
from win11_notepad.document import DocumentTab, detect_encoding_and_eol, encode_text, lost_characters


def pump(ms=0):
    end = GLib.get_monotonic_time() + ms * 1000
    while True:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if GLib.get_monotonic_time() >= end:
            return
        GLib.usleep(5000)


class TempCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def file(self, name, data):
        p = self.dir / name
        p.write_bytes(data)
        return str(p)


class TestWriteFile(TempCase):
    def leftovers(self):
        return [n for n in os.listdir(self.dir) if n.endswith(".tmp")]

    def test_replaces_content_and_keeps_permissions(self):
        p = self.file("a.sh", b"old")
        os.chmod(p, 0o751)
        fileio.write_file(p, b"new")
        self.assertEqual(Path(p).read_bytes(), b"new")
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o751)
        self.assertEqual(self.leftovers(), [])

    def test_new_file_gets_normal_permissions(self):
        p = self.dir / "n.txt"
        fileio.write_file(p, b"x")
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o666 & ~fileio._UMASK)

    def test_interrupted_write_keeps_the_original(self):
        p = self.file("a.txt", b"original")
        for broken in ("os.replace", "os.fsync"):
            with mock.patch(broken, side_effect=OSError(28, "No space left on device")):
                with self.assertRaises(OSError):
                    fileio.write_file(p, b"new")
            self.assertEqual(Path(p).read_bytes(), b"original")
            self.assertEqual(self.leftovers(), [])

    def test_a_slow_disk_does_not_hold_the_caller(self):
        release = threading.Event()
        p = self.file("a.txt", b"old")
        with mock.patch("os.fsync", side_effect=lambda fd: release.wait(10)):
            fileio.write_file(p, b"new", sync="later")   # would hang here if it waited
            self.assertEqual(Path(p).read_bytes(), b"new")
            release.set()
            for th in threading.enumerate():
                if th is not threading.current_thread():
                    th.join(10)

    def test_symlink_and_hard_link_survive(self):
        p = self.file("real.txt", b"old")
        link, hard = self.dir / "link.txt", self.dir / "hard.txt"
        link.symlink_to(p)
        fileio.write_file(link, b"via link")
        self.assertTrue(link.is_symlink())
        self.assertEqual(Path(p).read_bytes(), b"via link")
        os.link(p, hard)
        fileio.write_file(p, b"both")
        self.assertEqual(hard.read_bytes(), b"both")

    @unittest.skipIf(os.geteuid() == 0, "root ignores permissions")
    def test_read_only_file_and_folder(self):
        p = self.file("ro.txt", b"keep")
        os.chmod(p, 0o444)
        with self.assertRaises(PermissionError):
            fileio.write_file(p, b"new")
        self.assertEqual(Path(p).read_bytes(), b"keep")
        os.chmod(p, 0o644)
        os.chmod(self.dir, 0o555)   # cannot create the temporary file here
        try:
            fileio.write_file(p, b"longer text")
            fileio.write_file(p, b"short")
        finally:
            os.chmod(self.dir, 0o755)
        self.assertEqual(Path(p).read_bytes(), b"short")


class TestEncoding(unittest.TestCase):
    def test_every_ansi_byte_survives(self):
        raw = bytes(b for b in range(256) if b not in (10, 13)) + b"\n"
        text, enc, eol = detect_encoding_and_eol(raw)
        self.assertEqual((enc, eol), ("ANSI", "LF"))
        self.assertEqual(lost_characters(text, enc), "")
        self.assertEqual(encode_text(text, enc, eol), raw)

    def test_lost_characters(self):
        self.assertEqual(lost_characters("preço → 5€ 日本→", "ANSI"), "→日本")
        self.assertEqual(lost_characters("preço → 5€", "UTF-8"), "")


class TestMarkdownIsLossless(unittest.TestCase):
    SAMPLES = [
        "# T\n\ntexto **n** e *i* e ~~r~~\n", "* a\n* b\n", "- a\n- b", "• literal", "****\n", "~~~~\ncode\n~~~~\n",
        "# ", "#  dois espaços", "# - x", "# • x", "a\x0cb\u2028c", "***x*** **a*b*c**", "[site](https://a.b/c?d=1) fim",
        "![img](a.png)", "- ", "2 * 3 * 4", "[**a**](u)", "| a | b |\n| --- | --- |\n", "",
    ]

    def formatted(self, src, strict=False):
        t = DocumentTab(mode="markdown_formatted")
        t.load_source(src, strict=strict)
        return t

    def test_samples_stay_formatted_and_identical(self):
        for src in self.SAMPLES:
            t = self.formatted(src, strict=True)
            self.assertEqual((t.mode, t.source_text()), ("markdown_formatted", src))

    def test_random_text_never_changes(self):
        rnd = random.Random(7)
        parts = ["*", "**", "***", "~~", "# ", "## ", "- ", "* ", "• ", "\n", " ", "a", "é", "[", "](", ")", "[x](u)", "`", "1. "]
        syntax = 0
        for _ in range(3000):
            src = "".join(rnd.choice(parts) for _ in range(rnd.randint(1, 14)))
            t = self.formatted(src, strict=True)
            self.assertEqual(t.source_text(), src)
            syntax += t.mode == "markdown_syntax"
        self.assertLess(syntax, 300)   # the fallback is for odd cases only

    def select(self, t, word):
        i = t.get_text().index(word)
        t.buf.select_range(t.buf.get_iter_at_offset(i), t.buf.get_iter_at_offset(i + len(word)))

    def test_undo_brings_formatting_back(self):
        src = "a **negrito** b *it* c"
        t = self.formatted(src)
        self.select(t, "negrito b it")
        t.buf.delete_selection(True, True)
        self.assertEqual(t.source_text(), "a  c")
        t.undo_mgr.undo()
        self.assertEqual(t.source_text(), src)

    def test_list_toggle_keeps_inline_formatting(self):
        t = self.formatted("um **dois**")
        md.toggle_list(t)
        self.assertEqual(t.source_text(), "- um **dois**")
        md.toggle_list(t, numbered=True)
        self.assertEqual(t.source_text(), "1. um **dois**")
        md.toggle_list(t, numbered=True)
        self.assertEqual(t.source_text(), "um **dois**")


class TestModifiedFlag(TempCase):
    def tab(self, src, mode="plain"):
        t = DocumentTab()
        t.load_source(src, mode)
        t.mark_saved(self.file("f.txt", src.encode()))
        return t

    def test_undo_back_to_the_saved_text(self):
        t = self.tab("abc")
        t.buf.insert_at_cursor("x")
        self.assertTrue(t.modified)
        t.undo_mgr.undo()
        self.assertFalse(t.modified)
        t.undo_mgr.redo()
        self.assertTrue(t.modified)

    def test_formatting_counts_as_a_change(self):
        t = self.tab("um dois", "markdown_formatted")
        t.buf.select_range(t.buf.get_start_iter(), t.buf.get_iter_at_offset(2))
        md.toggle_inline_tag(t, "bold")
        self.assertTrue(t.modified)
        md.toggle_inline_tag(t, "bold")
        self.assertFalse(t.modified)

    def test_search_highlight_does_not(self):
        t = self.tab("um dois")
        rev = t.revision
        t.buf.apply_tag_by_name("find_match", t.buf.get_start_iter(), t.buf.get_end_iter())
        self.assertEqual((t.modified, t.revision), (False, rev))

    def test_encoding_there_and_back(self):
        t = self.tab("abc")
        t.encoding = "ANSI"
        t.notify_changed()
        self.assertTrue(t.modified)
        t.encoding = t.saved_encoding
        t.notify_changed()
        self.assertFalse(t.modified)

    def test_typing_does_not_copy_a_large_text(self):
        t = self.tab("linha\n" * 200_000)
        with mock.patch.object(t, "get_text", side_effect=AssertionError("copied the whole text")):
            t.buf.insert_at_cursor("abc")
            t.get_display_title()
        self.assertTrue(t.modified)


class AppCase(TempCase):
    """Runs the real application object against a private configuration folder."""
    count = 0

    def setUp(self):
        super().setUp()
        conf = self.dir / "conf"
        for name, value in (
            ("CONFIG_DIR", conf), ("CONFIG_FILE", conf / "settings.json"), ("SESSION_FILE", conf / "session.json")
        ):
            p = mock.patch.object(cfg_mod, name, value)
            p.start()
            self.addCleanup(p.stop)

    def app(self, **settings):
        AppCase.count += 1
        a = NotepadApp(flags=Gio.ApplicationFlags.NON_UNIQUE, application_id=f"dev.cleanroom.Win11Notepad.Safety{AppCase.count}")
        a.config.data.update(settings)
        a.config.save()
        a.register()
        self.addCleanup(self.crash, a)
        return a

    def crash(self, app):
        """Drop the application without any of its closing steps."""
        app._cancel_session_timer()
        app._session_final = True
        with mock.patch.object(app.config, "save_session"), mock.patch.object(app, "quit"):
            for w in list(app.notepad_windows):
                w.destroy()
        pump()

    def autosave(self, app):
        """Let the timer fire by itself and wait for the disk."""
        self.assertTrue(app._session_timer, "no autosave scheduled")
        for _ in range(100):
            pump(50)
            if not app._session_timer:
                break
        self.assertFalse(app._session_timer)
        for th in threading.enumerate():
            if th is not threading.current_thread() and th.daemon:
                th.join(10)

    def open(self, app, *paths):
        app.do_open([Gio.File.new_for_path(p) for p in paths], len(paths), "")
        pump()

    def texts(self, app):
        return [[t.source_text() for t in w.tabs] for w in app.notepad_windows]

    def answers(self, win, *replies):
        asked = []
        replies = list(replies)

        def ask(_o, _p, _title, message, choices):
            asked.append(message)
            reply = replies.pop(0)
            self.assertIn(reply, [c[0] for c in choices])
            return reply
        win.dialog_mgr.ask = ask
        return asked


class TestSession(AppCase):
    def start_with_draft(self, **settings):
        a = self.app(**settings)
        a.do_activate()
        a.notepad_windows[0].tabs[0].buf.set_text("rascunho")
        return a

    def test_opening_a_file_brings_the_draft_along(self):
        a = self.start_with_draft()
        a.notepad_windows[0].request_close_window()
        pump()
        b = self.app()
        self.open(b, self.file("x.txt", b"arquivo\n"))
        self.assertEqual(self.texts(b), [["rascunho", "arquivo\n"]])
        self.assertEqual(b.notepad_windows[0].active_idx, 1)
        b.notepad_windows[0].request_close_window()
        pump()
        c = self.app()
        c.do_activate()
        self.assertEqual(self.texts(c), [["rascunho", "arquivo\n"]])

    def test_autosave_survives_a_crash_in_every_startup_mode(self):
        for mode in ("restore", "new_window"):
            with self.subTest(mode):
                a = self.start_with_draft(startup_mode=mode)
                a.open_new_window().tabs[0].buf.set_text("outra janela")
                self.autosave(a)
                self.crash(a)
                self.assertEqual(stat.S_IMODE(os.stat(cfg_mod.SESSION_FILE).st_mode), 0o600)
                b = self.app(startup_mode=mode)
                b.do_activate()
                self.assertEqual(self.texts(b), [["rascunho"], ["outra janela"]])
                # A crash right after starting must not lose it either
                self.crash(b)
                c = self.app(startup_mode=mode)
                c.do_activate()
                self.assertEqual(self.texts(c), [["rascunho"], ["outra janela"]])
                self.crash(c)
                cfg_mod.SESSION_FILE.unlink()

    def test_without_session_restore_saved_files_do_not_reopen(self):
        a = self.app(startup_mode="new_window")
        self.open(a, self.file("x.txt", b"arquivo"))
        a.save_live_session()
        self.crash(a)
        b = self.app(startup_mode="new_window")
        b.do_activate()
        self.assertEqual(self.texts(b), [[""]])

    def test_discarded_tab_does_not_come_back(self):
        a = self.start_with_draft()
        w = a.notepad_windows[0]
        w.new_tab()
        a.save_live_session()
        w._remove_tab_now(0)
        self.autosave(a)
        self.crash(a)
        b = self.app()
        b.do_activate()
        self.assertEqual(self.texts(b), [[""]])

    def test_unsaved_markdown_keeps_its_formatting(self):
        src = "# T\n\n**negrito** e [site](http://a.b)\n"
        a = self.app()
        self.open(a, self.file("n.md", src.encode()))
        t = a.notepad_windows[0].tabs[0]
        t.buf.insert(t.buf.get_end_iter(), "mais")
        a.notepad_windows[0].request_close_window()
        pump()
        b = self.app()
        b.do_activate()
        t = b.notepad_windows[0].tabs[0]
        self.assertEqual((t.source_text(), t.mode, t.modified), (src + "mais", "markdown_formatted", True))

    def test_restored_change_knows_the_file_on_disk(self):
        p = self.file("x.txt", b"abc")
        a = self.app()
        self.open(a, p)
        a.notepad_windows[0].tabs[0].buf.set_text("abcd")
        a.notepad_windows[0].request_close_window()
        pump()
        b = self.app()
        b.do_activate()
        w = b.notepad_windows[0]
        t = w.tabs[0]
        self.assertTrue(t.modified)
        t.buf.set_text("abc")
        self.assertFalse(t.modified)
        t.buf.set_text("abcde")
        self.assertEqual(self.answers(w), [])
        self.assertTrue(w.save_doc(t))
        self.assertEqual(Path(p).read_bytes(), b"abcde")

    def test_file_that_is_gone(self):
        p, q = self.file("x.txt", b"abc"), self.file("y.txt", b"def")
        a = self.app()
        self.open(a, p, q)
        a.notepad_windows[0].tabs[1].buf.set_text("so aqui")
        a.notepad_windows[0].request_close_window()
        pump()
        os.unlink(p)
        os.unlink(q)
        b = self.app()
        b.do_activate()
        self.assertEqual(self.texts(b), [["so aqui"]])   # an empty tab would invite saving over x.txt
        self.assertTrue(b.notepad_windows[0].tabs[0].modified)

    def test_damaged_session_is_kept_aside(self):
        cfg_mod.CONFIG_DIR.mkdir()
        cfg_mod.SESSION_FILE.write_text('{"windows": [{"tabs": [{"text": "resg')
        a = self.app()
        a.do_activate()
        self.assertEqual(self.texts(a), [[""]])
        self.assertIn("resg", (cfg_mod.CONFIG_DIR / "session.damaged.json").read_text())

    def test_older_background_save_never_wins(self):
        a = self.app()
        a.config.save_session([{"tabs": [], "n": 1}])
        old = (a.config._session_seq, cfg_mod.SESSION_FILE, [{"n": "old"}])
        a.config.save_session([{"n": "new"}])
        a.config._write_session(*old)
        self.assertEqual(json.loads(cfg_mod.SESSION_FILE.read_text())["windows"], [{"n": "new"}])


class TestFiles(AppCase):
    def opened(self, name, data, **settings):
        p = self.file(name, data)
        a = self.app(**settings)
        self.open(a, p)
        w = a.notepad_windows[0]
        return a, w, w.tabs[0], Path(p)

    def test_open_and_save_changes_nothing(self):
        samples = {
            "bin.dat": bytes(range(256)).replace(b"\r", b"") * 2, "nul.txt": b"abc\0def\0",
            "n.md": "* a\n****\n~~~~\nx\n~~~~\n# \n".encode(), "u16.txt": b"\xff\xfe" + "é\r\n".encode("utf-16-le"),
        }
        for name, data in samples.items():
            with self.subTest(name):
                _, w, t, p = self.opened(name, data)
                self.assertFalse(t.modified)
                self.assertTrue(w.save_doc(t))
                self.assertEqual(p.read_bytes(), data)

    def test_ansi_loss_is_asked_first(self):
        _, w, t, p = self.opened("a.txt", "preço".encode("cp1252"))
        t.buf.insert(t.buf.get_end_iter(), " →")
        asked = self.answers(w, "cancel", "anyway", "utf8")
        self.assertFalse(w.save_doc(t))
        self.assertEqual(p.read_bytes(), "preço".encode("cp1252"))
        self.assertTrue(t.modified)
        self.assertIn("→", asked[0])
        self.assertTrue(w.save_doc(t))
        self.assertEqual(p.read_bytes(), "preço ?".encode("cp1252"))
        self.assertTrue(w.save_doc(t))
        self.assertEqual(p.read_bytes().decode("utf-8"), "preço →")
        self.assertEqual((t.encoding, t.modified), ("UTF-8", False))

    def test_change_by_another_program(self):
        _, w, t, p = self.opened("a.txt", b"um\n")
        asked = self.answers(w, "reload", "cancel")
        p.write_bytes(b"um\n")
        os.utime(p, (1, 1))
        w.check_external_change(t)
        self.assertEqual((asked, t.modified), ([], False))   # same content: nothing to ask
        p.write_bytes(b"dois dois\n")
        w.check_external_change(t)
        self.assertEqual((t.get_text(), t.modified), ("dois dois\n", False))
        p.write_bytes(b"tres\n")
        w.check_external_change(t)
        w.check_external_change(t)
        self.assertEqual((t.get_text(), t.modified, len(asked)), ("dois dois\n", True, 2))
        self.assertTrue(w.save_doc(t))   # already answered: saving does not ask again
        self.assertEqual(p.read_bytes(), b"dois dois\n")

    def test_saving_over_somebody_elses_change(self):
        _, w, t, p = self.opened("a.txt", b"um")
        t.buf.set_text("meu")
        p.write_bytes(b"de outro")
        self.answers(w, "cancel", "overwrite")
        self.assertFalse(w.save_doc(t))
        self.assertEqual(p.read_bytes(), b"de outro")
        self.assertTrue(w.save_doc(t))
        self.assertEqual(p.read_bytes(), b"meu")

    def test_deleted_file_becomes_unsaved_work(self):
        _, w, t, p = self.opened("a.txt", b"um")
        p.unlink()
        self.answers(w)
        w.check_external_change(t)
        self.assertTrue(t.modified)
        p.write_bytes(b"um")   # a disk that was mounted again
        w.check_external_change(t)
        self.assertFalse(t.modified)

    def test_same_file_opens_only_once(self):
        a, w, t, p = self.opened("a.txt", b"um")
        w.new_tab()
        link = self.dir / "link.txt"
        link.symlink_to(p)
        self.open(a, str(link))
        self.assertEqual((len(w.tabs), w.active_idx), (2, 0))

    def test_open_in_new_window_setting(self):
        a, w, t, p = self.opened("a.txt", b"um", open_files_mode="new_window")
        self.open(a, self.file("b.txt", b"dois"))
        self.assertEqual(self.texts(a), [["um"], ["dois"]])

    def test_question_waits_for_the_click(self):
        _, w, t, p = self.opened("a.txt", b"um")

        def click(label):
            card = w.dialog_mgr._card_holder.get_children()[0]
            footer = card.get_child().get_children()[1]
            next(b for b in footer.get_children() if b.get_label() == label).clicked()
            return False
        ask = lambda: w.dialog_mgr.ask(w.root_overlay, w.palette, "t", "m", [("a", "A"), ("b", "B")])
        GLib.timeout_add(50, click, "B")
        self.assertEqual(ask(), "b")
        GLib.timeout_add(50, w.dialog_mgr.handle_escape)
        self.assertEqual(ask(), "cancel")
        GLib.timeout_add(50, lambda: w.destroy())
        self.assertEqual(ask(), "cancel")

    def test_link_keeps_its_address(self):
        _, w, t, p = self.opened("a.md", b"x ")
        with mock.patch("win11_notepad.window.show_link_dialog", side_effect=lambda *a, **k: a[4]("site", "http://a.b/c (1)")):
            t.buf.place_cursor(t.buf.get_end_iter())
            w._open_link()
        w.save_doc(t)
        self.assertEqual(p.read_bytes(), b"x [site](http://a.b/c%20%281%29)")

    def test_replace_keeps_formatting_and_undoes_at_once(self):
        src = b"**um** x *um*\n"
        _, w, t, p = self.opened("a.md", src)
        w.findbar.open_bar(True)
        w.findbar.find_entry.set_text("um")
        w.findbar.replace_entry.set_text("dois")
        w.findbar.replace_all()
        self.assertEqual(t.source_text(), "**dois** x *dois*\n")
        t.undo_mgr.undo()
        self.assertEqual(t.source_text().encode(), src)

    def test_replace_after_editing_hits_the_right_text(self):
        _, w, t, p = self.opened("a.txt", b"alvo resto")
        w.findbar.open_bar(True)
        w.findbar.find_entry.set_text("alvo")
        w.findbar.replace_entry.set_text("X")
        t.buf.insert(t.buf.get_start_iter(), "12345 ")
        w.findbar.replace_one()   # text moved: searches again instead of using old positions
        w.findbar.replace_one()
        self.assertEqual(t.get_text(), "12345 X resto")

    def test_switching_views_keeps_the_text_and_the_flag(self):
        src = "# T\n* a\n**b**\n"
        _, w, t, p = self.opened("a.md", src.encode())
        for mode in ("markdown_syntax", "markdown_formatted"):
            w._toggle_markdown_mode(mode)
            self.assertEqual((t.mode, t.source_text(), t.modified), (mode, src, False))


if __name__ == "__main__":
    unittest.main()
