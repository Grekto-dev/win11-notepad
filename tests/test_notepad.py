"""Automated unit & GTK UI verification tests for win11-notepad."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, Gtk

from win11_notepad import config as cfg_mod
from win11_notepad.app import NotepadApp
from win11_notepad.config import AppConfig
from win11_notepad.document import DocumentTab, detect_encoding_and_eol, encode_text
from win11_notepad import markdown_engine as md
from win11_notepad.window import NotepadWindow


class TestEncodingAndDocument(unittest.TestCase):
    def test_encodings_roundtrip(self):
        sample = "Linha 1\nAção é ótima\nLinha 3"
        for enc in ("UTF-8", "UTF-8 com BOM", "UTF-16 LE", "UTF-16 BE", "ANSI"):
            for eol in ("CRLF", "LF", "CR"):
                raw = encode_text(sample, enc, eol)
                txt, det_enc, det_eol = detect_encoding_and_eol(raw)
                self.assertEqual(txt, sample)
                self.assertEqual(det_enc, enc)
                self.assertEqual(det_eol, eol)

    def test_undo_redo_and_title(self):
        tab = DocumentTab()
        self.assertEqual(tab.get_display_title("en"), "Untitled")
        self.assertEqual(tab.get_display_title("pt-BR"), "Sem título")
        tab.buf.insert_at_cursor("Ola")
        self.assertEqual(tab.get_display_title("en"), "Ola")
        tab.buf.insert_at_cursor(" mundo")
        self.assertEqual(tab.get_text(), "Ola mundo")
        self.assertTrue(tab.undo_mgr.can_undo())
        tab.undo_mgr.undo()
        self.assertNotEqual(tab.get_text(), "Ola mundo")
        tab.undo_mgr.redo()
        self.assertEqual(tab.get_text(), "Ola mundo")


class TestMarkdownEngine(unittest.TestCase):
    def test_markdown_roundtrip(self):
        tab = DocumentTab(mode="markdown_formatted")
        md_src = "# Titulo\n**Negrito** e *Italico* e ~~Tachado~~\n- Item um"
        md.load_markdown_into_formatted_buffer(tab.buf, md_src)
        out = md.serialize_buffer_to_markdown(tab.buf)
        self.assertIn("# Titulo", out)
        self.assertIn("**Negrito**", out)
        self.assertIn("*Italico*", out)
        self.assertIn("~~Tachado~~", out)
        self.assertIn("- Item um", out)

    def test_table_insert(self):
        tab = DocumentTab(mode="markdown_formatted")
        md.insert_table_markdown(tab, 3, 2)
        self.assertIn("| Column 1 | Column 2 | Column 3 |", tab.get_text())
        self.assertIn("| --- | --- | --- |", tab.get_text())
        tab2 = DocumentTab(mode="markdown_formatted")
        md.insert_table_markdown(tab2, 2, 1, col_word="Coluna")
        self.assertIn("| Coluna 1 | Coluna 2 |", tab2.get_text())


class TestNotepadWindowUI(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_dir, self._old_file, self._old_sess = cfg_mod.CONFIG_DIR, cfg_mod.CONFIG_FILE, cfg_mod.SESSION_FILE
        cfg_mod.CONFIG_DIR = Path(self._tmp.name)
        cfg_mod.CONFIG_FILE = Path(self._tmp.name) / "settings.json"
        cfg_mod.SESSION_FILE = Path(self._tmp.name) / "session.json"

    def tearDown(self):
        cfg_mod.CONFIG_DIR, cfg_mod.CONFIG_FILE, cfg_mod.SESSION_FILE = self._old_dir, self._old_file, self._old_sess
        self._tmp.cleanup()

    def _pump(self, n=10):
        for _ in range(n):
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)

    def test_window_lifecycle_find_replace_and_themes(self):
        cfg = AppConfig()
        cfg.data["theme"] = "dark"
        cfg.data["language"] = "pt-BR"
        cfg.data["startup_mode"] = "new_window"
        win = NotepadWindow(None, cfg)
        self._pump()

        doc = win.current_doc()
        doc.buf.set_text("Linha um teste\nLinha dois bloco\nLinha tres teste")
        self._pump()
        self.assertEqual(doc.get_display_title("pt-BR"), "Linha um teste")
        self.assertTrue(doc.modified)

        win.findbar.open_bar(True)
        win.findbar.find_entry.set_text("teste")
        self._pump()
        self.assertEqual(len(win.findbar._matches), 2)
        win.findbar.replace_entry.set_text("nota")
        win.findbar.replace_all()
        self._pump()
        self.assertEqual(doc.get_text(), "Linha um nota\nLinha dois bloco\nLinha tres nota")
        win.findbar.close_bar()

        win.new_tab("markdown_formatted")
        self._pump()
        self.assertEqual(len(win.tabs), 2)
        win._zoom_step(20)
        self.assertEqual(win.current_doc().zoom, 120)
        win._zoom_step(absolute=100)
        self.assertEqual(win.current_doc().zoom, 100)

        win.open_settings()
        self._pump()
        self.assertTrue(win.in_settings)
        win.settings_view._set_theme("light")
        self._pump()
        self.assertFalse(win.palette["is_dark"])
        win.settings_view._set_theme("dark")
        self._pump()
        self.assertTrue(win.palette["is_dark"])
        win.close_settings()
        self._pump()
        self.assertFalse(win.in_settings)

        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tf:
            tmp_path = tf.name
        try:
            win.tabs[0].file_path = tmp_path
            self.assertTrue(win.save_doc(win.tabs[0]))
            self.assertFalse(win.tabs[0].modified)
            self.assertTrue(os.path.exists(tmp_path))
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

        win.destroy()
        self._pump()

    def test_dropdown_hover_switch_and_outside_click(self):
        cfg = AppConfig()
        cfg.data["theme"] = "light"
        cfg.data["language"] = "en"
        cfg.data["startup_mode"] = "new_window"
        win = NotepadWindow(None, cfg)
        win.move(80, 80)
        win.present()
        self._pump(15)

        win.on_menubar_action("arquivo", (12, 29), [])
        self._pump(10)
        self.assertEqual(win._active_menu_id, "arquivo")
        self.assertIsNotNone(win._active_menu)

        mb_x, mb_y = win.menubar.get_window().get_origin()[1:]
        win._on_menu_outside_motion(mb_x + 85, mb_y + 16)
        self._pump(10)
        self.assertEqual(win._active_menu_id, "editar")

        win._on_menu_outside_motion(mb_x + 140, mb_y + 16)
        self._pump(10)
        self.assertEqual(win._active_menu_id, "exibir")

        ev = Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
        ev.x_root = mb_x + 500
        ev.y_root = mb_y + 300
        ev.button = 1
        win._active_menu._on_win_press(win._active_menu, ev)
        self._pump(10)
        self.assertIsNone(win._active_menu)
        self.assertIsNone(win._active_menu_id)

        win.destroy()
        self._pump()

    def test_language_switch_and_system_titlebar(self):
        cfg = AppConfig()
        self.assertEqual(cfg.get("language"), "en")
        self.assertFalse(cfg.get("use_system_title_bar"))
        cfg.data["startup_mode"] = "new_window"

        win = NotepadWindow(None, cfg)
        win.move(90, 90)
        win.present()
        self._pump(15)

        self.assertEqual(win.lang, "en")
        self.assertEqual(win.get_title(), "Untitled - Notepad")
        self.assertEqual(win.findbar.find_entry.get_placeholder_text(), "Find")
        self.assertFalse(win.get_decorated())

        win.open_settings()
        self._pump(10)
        win.settings_view.cb_lang.set_active(1)
        self._pump(10)
        self.assertEqual(win.lang, "pt-BR")
        self.assertEqual(win.get_title(), "Sem título - Bloco de notas")
        self.assertEqual(win.findbar.find_entry.get_placeholder_text(), "Localizar")
        self.assertEqual(win.settings_view.b_help.get_label(), "Atalhos de Teclado")

        win.settings_view.cb_lang.set_active(0)
        self._pump(10)
        self.assertEqual(win.lang, "en")
        self.assertEqual(win.get_title(), "Untitled - Notepad")

        win.settings_view.chk_sys_titlebar._on_click()
        self._pump(15)
        self.assertTrue(win.use_system_title_bar)
        self.assertTrue(win.get_decorated())
        win.settings_view.chk_sys_titlebar._on_click()
        self._pump(15)
        self.assertFalse(win.use_system_title_bar)
        self.assertFalse(win.get_decorated())

        # Verify _WIN11_MAX_BUTTON hint does not crash and syncs cleanly on X11
        win._sync_win11_max_button()

        win.destroy()
        self._pump()

        cfg2 = AppConfig()
        self.assertEqual(cfg2.get("language"), "en")
        self.assertFalse(cfg2.get("use_system_title_bar"))

    def test_rounded_corners_alpha_mask(self):
        import cairo
        cfg = AppConfig()
        cfg.data["use_system_title_bar"] = False
        win = NotepadWindow(None, cfg)
        win.present()
        self._pump(15)

        aw, ah = win.get_allocated_width(), win.get_allocated_height()
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, aw, ah)
        cr = cairo.Context(surf)
        win.draw(cr)
        surf.flush()
        data = surf.get_data()
        stride = surf.get_stride()

        def alpha_at(px, py):
            return data[py * stride + px * 4 + 3]

        # Corner (0, 0) outside radius 8 must be transparent; interior (16, 16) opaque
        self.assertEqual(alpha_at(0, 0), 0)
        self.assertEqual(alpha_at(aw - 1, 0), 0)
        self.assertEqual(alpha_at(0, ah - 1), 0)
        self.assertEqual(alpha_at(aw - 1, ah - 1), 0)
        self.assertGreater(alpha_at(16, 16), 200)
        self.assertGreater(alpha_at(aw - 17, ah - 17), 200)

        win.destroy()
        self._pump()

    def test_single_vs_multi_window_session_restore(self):
        flags = Gio.ApplicationFlags.NON_UNIQUE
        app = NotepadApp(flags=flags, application_id="dev.cleanroom.Win11Notepad.TestOne")
        app.register()
        app.do_activate()
        self._pump(10)
        self.assertEqual(len(app.notepad_windows), 1)
        w1 = app.notepad_windows[0]
        w1.tabs[0].buf.set_text("Draft A")
        w1.new_tab()
        w1.tabs[1].buf.set_text("Draft B")
        self.assertTrue(w1.tabs[0].modified)
        self.assertTrue(w1.tabs[1].modified)

        # Single window closes without save prompt and saves all tabs
        w1.request_close_window()
        self._pump(10)
        self.assertEqual(len(app.notepad_windows), 0)

        # Reopen app -> restores both unsaved tabs into window 1
        app2 = NotepadApp(flags=flags, application_id="dev.cleanroom.Win11Notepad.TestTwo")
        app2.register()
        app2.do_activate()
        self._pump(10)
        self.assertEqual(len(app2.notepad_windows), 1)
        w1 = app2.notepad_windows[0]
        self.assertEqual([t.get_text() for t in w1.tabs], ["Draft A", "Draft B"])

        # Opening a new autonomous window while restored window is open opens EMPTY
        app2.do_activate()
        self._pump(10)
        self.assertEqual(len(app2.notepad_windows), 2)
        w2 = app2.notepad_windows[1]
        self.assertEqual([t.get_text() for t in w2.tabs], [""])
        self.assertFalse(w2.tabs[0].modified)
        w2.tabs[0].buf.set_text("Window 2 Keep")

        # Closing 1 of 2 open windows prompts to save modified tabs and does NOT restore them
        w1.request_close_window()
        self._pump(10)
        self.assertTrue(w1.dialog_mgr.is_open())
        for _ in range(2):
            self.assertTrue(w1.dialog_mgr.is_open())
            card = w1.dialog_mgr._card_holder.get_children()[0]
            footer = card.get_child().get_children()[1]
            b_dont = footer.get_children()[1]
            b_dont.clicked()
            self._pump(10)
        self.assertEqual(len(app2.notepad_windows), 1)
        self.assertIs(app2.notepad_windows[0], w2)
        stored = [t["text"] for w in app2.config.load_session() for t in w["tabs"]]
        self.assertEqual(stored, ["Window 2 Keep"])

        # Remaining single window goes back to auto-restore on close (no prompt!)
        w2.request_close_window()
        self._pump(10)
        self.assertEqual(len(app2.notepad_windows), 0)

        # Reopening restores ONLY w2
        app3 = NotepadApp(flags=flags, application_id="dev.cleanroom.Win11Notepad.TestThree")
        app3.register()
        app3.do_activate()
        self._pump(10)
        self.assertEqual(len(app3.notepad_windows), 1)
        self.assertEqual([t.get_text() for t in app3.notepad_windows[0].tabs], ["Window 2 Keep"])
        app3.notepad_windows[0].destroy()
        self._pump()


if __name__ == "__main__":
    unittest.main()
