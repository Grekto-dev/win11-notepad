"""Measured look of the interface: geometry, selection, tooltips, menus and dialogs."""
import inspect
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango

from win11_notepad import config as cfg_mod
from win11_notepad import dialogs, icons, i18n, theme
from win11_notepad import markdown_engine as md
from win11_notepad.config import AppConfig
from win11_notepad.editor import font_extra_leading
from win11_notepad.window import NotepadWindow


def pump(ms=0):
    end = GLib.get_monotonic_time() + ms * 1000
    while True:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if GLib.get_monotonic_time() >= end:
            return
        GLib.usleep(4000)


def find(widget, kind):
    """Every descendant of a type, in order."""
    out = [widget] if isinstance(widget, kind) else []
    if isinstance(widget, Gtk.Container):
        for c in widget.get_children():
            out += find(c, kind)
    return out


class WindowCase(unittest.TestCase):
    theme = "dark"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, value in (("CONFIG_DIR", Path(tmp.name)), ("CONFIG_FILE", Path(tmp.name) / "s"), ("SESSION_FILE", Path(tmp.name) / "e")):
            p = mock.patch.object(cfg_mod, name, value)
            p.start()
            self.addCleanup(p.stop)
        cfg = AppConfig()
        cfg.data.update(language="pt-BR", theme=self.theme)
        self.win = NotepadWindow(None, cfg)
        self.addCleanup(self.win.destroy)
        self.win.present()
        pump(200)

    def text(self, text, mode="plain"):
        doc = self.win.current_doc()
        doc.load_source(text, mode)
        self.win.apply_editor_font_and_wrap()
        pump(60)
        return doc

    def select(self, a, b):
        buf = self.win.current_doc().buf
        buf.select_range(buf.get_iter_at_offset(a), buf.get_iter_at_offset(b if b >= 0 else buf.get_char_count()))
        pump(30)

    def pixels(self, widget):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, widget.get_allocated_width(), widget.get_allocated_height())
        widget.draw(cairo.Context(surf))
        surf.flush()
        data, stride = surf.get_data(), surf.get_stride()
        return lambda x, y: "#%02x%02x%02x" % tuple(data[y * stride + x * 4 + k] for k in (2, 1, 0))


class TestEditor(WindowCase):
    theme = "light"

    def test_line_gap_of_the_font_is_added(self):
        tv = self.win.text_view
        self.text("um\ndois\ntres")
        fd = tv.get_style_context().get_font(Gtk.StateFlags.NORMAL)
        metrics = tv.get_pango_context().get_metrics(fd, None)
        extra = font_extra_leading(metrics)
        self.assertEqual(tv.get_pixels_above_lines(), extra)
        layout = tv.create_pango_layout("um")
        layout.set_font_description(fd)
        y0, h = tv.get_line_yrange(tv.get_buffer().get_iter_at_line(1))
        self.assertAlmostEqual(h, layout.get_pixel_size()[1] + extra, delta=1)

    def test_selection_ends_near_the_text(self):
        tv = self.win.text_view
        self.text("Linha um\n\nLinha dois bloco")
        self.select(0, -1)
        rects = tv.selection_rects()
        self.assertEqual([r[4] for r in rects], [True, True, False])
        self.assertEqual(rects[1][2], tv.NEWLINE_W)   # an empty line still shows its break
        ends = [tv.get_iter_location(tv.get_buffer().get_iter_at_offset(o)).x for o in (8, 26)]
        self.assertEqual([rects[0][0] + rects[0][2] - tv.NEWLINE_W, rects[2][0] + rects[2][2]], ends)
        for a, b in zip(rects, rects[1:]):
            self.assertEqual(a[1] + a[3], b[1])   # no gap between lines
        px = self.pixels(tv)
        sel, bg = theme.LIGHT_PALETTE["editor_sel_bg"], theme.LIGHT_PALETTE["editor_bg"]
        for x, y, w, h, _ in rects:
            _, wy = tv.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, x, y)
            self.assertEqual(px(x + w - 1, wy + 1), sel)
            for right in (x + w + 1, tv.get_allocated_width() - 20):
                self.assertEqual(px(right, wy + 1), bg)

    def test_selection_of_wrapped_and_scrolled_text(self):
        tv = self.win.text_view
        self.text(("palavra " * 60 + "\n") * 40)
        self.select(5, -1)
        rects = tv.selection_rects()
        self.assertGreater(len(rects), 10)
        self.assertTrue(all(b[1] >= a[1] + a[3] - 1 for a, b in zip(rects, rects[1:])))
        tv.scroll_to_mark(tv.get_buffer().get_insert(), 0, False, 0, 0)
        pump(200)
        view = tv.get_visible_rect()
        self.assertLess(len(tv.selection_rects()), 80)   # only what is on screen
        self.assertGreater(tv.selection_rects()[-1][1], view.y)

    def test_headings_and_bullets(self):
        doc = self.text("# T\n## S\n- item\n- " + "longo " * 60, "markdown_formatted")
        table = doc.buf.get_tag_table()
        self.assertFalse(table.lookup("h1").get_property("weight-set"))
        sizes = [table.lookup(h).get_property("scale") for h in md.HEADING_TAGS]
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        tv = self.win.text_view
        text_x = tv.get_iter_location(doc.buf.get_iter_at_line_offset(2, 2)).x
        row = doc.buf.get_iter_at_line_offset(3, 2)
        self.assertEqual(tv.get_iter_location(row).x, text_x)
        self.assertTrue(tv.forward_display_line(row))
        tv.backward_display_line_start(row)
        self.assertAlmostEqual(tv.get_iter_location(row).x, text_x, delta=1)

    def test_link_colour_follows_the_theme(self):
        doc = self.text("[a](b)", "markdown_formatted")
        tag = doc.buf.get_tag_table().lookup("link:b")
        seen = []
        for name in ("dark", "light"):
            self.win.config.set("theme", name)
            self.win.apply_theme()
            want = Gdk.RGBA()
            want.parse(theme.get_palette(name)["link"])
            self.assertTrue(tag.get_property("foreground-rgba").equal(want))
            seen.append(want.to_string())
        self.assertNotEqual(*seen)


class TestBars(WindowCase):
    def test_tab_strip_loses_its_margin_when_maximized(self):
        bar = self.win.tabbar
        self.assertEqual((bar.height, bar._compute_layout(1068)[0][0]), (41, (48.0, 10, 238, 31)))
        bar.set_compact(True)
        self.assertEqual((bar.height, bar._compute_layout(1068)[0][0]), (32, (48.0, 0, 238, 32)))

    def test_every_toolbar_button_has_a_tip(self):
        bar = self.win.menubar
        for width in (1068, 560):
            items = bar._compute_items(width)
            for iid, x, y, w, h, kind in items:
                tip = bar._tooltip_at(x + w / 2, y + h / 2)
                if kind == "menu":
                    self.assertIsNone(tip)
                else:
                    self.assertTrue(tip and tip[0], iid)
        self.assertEqual(bar._tooltip_at(*[(x + 5, y + 5) for i, x, y, *_ in bar._compute_items(1068) if i == "bold"][0])[0], "Negrito (Ctrl+B)")

    def test_toolbar_never_overlaps_and_hides_nothing(self):
        bar = self.win.menubar
        for width in range(420, 1400, 20):
            items = sorted(bar._compute_items(width), key=lambda i: i[1])
            for a, b in zip(items, items[1:]):
                self.assertLessEqual(a[1] + a[3], b[1] + 0.01, f"{a[0]} over {b[0]} at {width} px")
            shown = {i[0] for i in items}
            self.assertEqual(len(shown & {"bold", "clearfmt"} | set(bar._overflow_ids) & {"bold", "clearfmt"}), 2)
            self.assertEqual(bool(bar._overflow_ids), "overflow" in shown, f"at {width} px")

    def test_tab_tips(self):
        bar = self.win.tabbar
        rects, plus = bar._compute_layout(bar.get_allocated_width())
        self.assertEqual(bar._tooltip_at(plus[0] + 5, plus[1] + 5)[0], "Adicionar nova guia (Ctrl+N)")
        x, y, *_ = bar._close_rect(rects[0])
        self.assertEqual(bar._tooltip_at(x + 5, y + 5)[0], "Fechar guia (Ctrl+W)")

    def test_window_keeps_its_active_look_under_a_menu(self):
        self.win.on_menubar_action("arquivo", (4, 32, 69), [])
        self.assertTrue(self.win.looks_active)
        menu = self.win._active_menu
        self.win.on_menubar_action("editar", (81, 32, 56), [])   # sliding to the next menu
        self.assertTrue(menu._closed)
        self.assertIsNotNone(self.win._active_menu)
        self.win._active_menu.close_menu()
        self.assertIsNone(self.win._active_menu)


    def test_only_the_caption_buttons_fade_without_focus(self):
        seen = []
        for active in (True, False):
            with mock.patch.object(NotepadWindow, "looks_active", active):
                seen.append([self.ink(bar) for bar in (self.win.menubar, self.win.statusbar)])
        self.assertEqual(*seen)

    def ink(self, bar):
        """Brightest pixel of a bar: its text and icons."""
        px = self.pixels(bar)
        return max(px(x, y) for x in range(0, bar.get_allocated_width()) for y in range(4, 28))


class TestSettings(WindowCase):
    def test_arrow_of_the_lists_is_not_stretched(self):
        self.win.on_menubar_action("settings", (0, 0, 32), [])
        pump(300)
        combo = self.win.settings_view.cb_lang
        px = self.pixels(combo)
        w, h = combo.get_allocated_width(), combo.get_allocated_height()
        ink = [(i, j) for i in range(w - 26, w - 6) for j in range(4, h - 4) if int(px(i, j)[1:3], 16) > 90]
        size = [max(p[k] for p in ink) - min(p[k] for p in ink) + 1 for k in (0, 1)]
        self.assertGreater(size[0], size[1])   # it used to be stretched into a V


class TestMenus(WindowCase):
    def menu(self, iid):
        self.win.on_menubar_action(iid, (100, 32, 48), [])
        m = self.win._active_menu
        self.addCleanup(m.close_menu)
        return m

    def test_nothing_is_cut_or_overlaps(self):
        for lang in ("en", "pt-BR"):
            self.win.set_language(lang)
            for iid in ("arquivo", "editar", "exibir", "headings", "lists", "table", "writing"):
                m = self.menu(iid)
                self.assertEqual(m.item_rects[-1][1] + m.PAD_Y, m.content_h)
                for it in m.items:
                    if it.separator:
                        continue
                    end = m.text_x + m._layout(it.label, it.font_size).get_pixel_size()[0]
                    self.assertLessEqual(end, m.shortcut_x if it.shortcut else m.content_w - 4, f"{lang} {iid} {it.label}")
                m.close_menu()

    def test_indent_needs_a_list(self):
        self.text("solto\n- item", "markdown_formatted")
        for line, expected in ((0, False), (1, True)):
            buf = self.win.current_doc().buf
            buf.place_cursor(buf.get_iter_at_line(line))
            m = self.menu("lists")
            self.assertEqual([i.enabled for i in m.items], [True, True, expected, expected])
            m.close_menu()

    def test_table_grid_cells(self):
        m = self.menu("table")
        for col, row in ((1, 1), (5, 5), (3, 2)):
            m._handle_motion_local(m.GRID_X + (col - 1) * m.GRID_PITCH_X + 10, m.GRID_Y + (row - 1) * m.GRID_PITCH_Y + 10)
            self.assertEqual(m._grid_hover, (col, row))


class TestDialogs(WindowCase):
    def card(self):
        pump(250)
        return self.win.dialog_mgr._card_holder.get_children()[0]

    def test_buttons_sit_in_the_middle_of_the_footer(self):
        openers = (
            self.win._open_goto, self.win._open_link, self.win._open_table_dialog, self.win.show_help_dialog,
            lambda: dialogs.show_save_prompt(self.win.dialog_mgr, self.win.root_overlay, self.win.palette, "a.txt", print, lang="pt-BR"),
        )
        for opener in openers:
            opener()
            card = self.card()
            px = self.pixels(card)
            h = card.get_allocated_height()
            top = next(y for y in range(h) if px(8, y) == self.win.palette["dialog_footer"])
            button = find(card, Gtk.Button)[0]
            _, by = button.translate_coordinates(card, 0, 0)
            above, below = by - top, h - by - button.get_allocated_height()
            self.assertLessEqual(abs(above - below), 2)
            self.assertEqual(button.get_allocated_height(), 32)
            self.win.dialog_mgr.dismiss()

    def test_goto_error_takes_no_room_until_needed(self):
        self.win._open_goto()
        card = self.card()
        h = card.get_allocated_height()
        find(card, Gtk.Entry)[0].set_text("999")
        find(card, Gtk.Button)[0].clicked()
        pump(60)
        self.assertGreater(card.get_allocated_height(), h)
        self.assertTrue(self.win.dialog_mgr.is_open())

    def test_shadow_is_under_the_card(self):
        self.win._open_goto()
        self.card()
        px = self.pixels(self.win.dialog_mgr._smoke)
        w, h = self.win.get_size()
        # Two spots away from the card, over nothing but smoke
        self.assertEqual(px(200, 200), px(w - 100, h - 100))

    def test_clear_button(self):
        self.win._open_goto()
        card = self.card()
        box = next(o for o in find(card, Gtk.Overlay) if hasattr(o, "btn_clear"))
        self.assertTrue(box.btn_clear.get_visible() or not self.win.is_active())
        box.btn_clear.on_click()
        self.assertEqual(box.entry.get_text(), "")
        self.assertFalse(box.btn_clear.get_visible())


class TestFindBar(WindowCase):
    def test_card_has_the_measured_size_and_fits_narrow_windows(self):
        bar = self.win.findbar
        for replace, height in ((False, 50), (True, 90)):
            bar.open_bar(replace)
            pump(500)
            a = bar.card.get_allocation()
            self.assertEqual((a.width, a.height), (bar.WIDTH, height))
        self.win.resize(480, 400)
        pump(400)
        self.assertLessEqual(bar.get_allocated_width(), self.win.get_allocated_width())

    def test_current_match_is_the_selection(self):
        doc = self.text("um dois um")
        bar = self.win.findbar
        bar.open_bar(False)
        bar.find_entry.set_text("um")
        tag = doc.buf.get_tag_table().lookup("find_match")
        marked = lambda: [doc.buf.get_iter_at_offset(o).has_tag(tag) for o in (0, 8)]
        self.assertEqual(marked(), [False, True])
        bar.find_next()
        self.assertEqual(marked(), [True, False])
        self.assertEqual(bar.find_box.info.get_text(), "2/2")
        bar.close_bar()
        self.assertEqual(marked(), [False, False])


class TestCommon(unittest.TestCase):
    def test_translations_cover_the_same_keys(self):
        self.assertEqual(set(i18n.STRINGS["en"]), set(i18n.STRINGS["pt-BR"]))

    def test_palettes_cover_the_same_colours(self):
        self.assertEqual(set(theme.DARK_PALETTE), set(theme.LIGHT_PALETTE))

    def test_icons_draw_inside_their_box_and_clean_up(self):
        for name, fn in inspect.getmembers(icons, inspect.isfunction):
            if not name.startswith("draw_") or list(inspect.signature(fn).parameters) != ["cr", "cx", "cy", "color"]:
                continue
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 40, 40)
            cr = cairo.Context(surf)
            fn(cr, 20.0, 20.0, "#ffffff")
            self.assertFalse(cr.has_current_point(), f"{name} leaves a path behind")
            surf.flush()
            data = surf.get_data()
            ink = [(i % 40, i // 40) for i in range(1600) if data[i * 4 + 3] > 20]
            self.assertTrue(ink, name)
            self.assertTrue(all(10 <= v <= 30 for p in ink for v in p), f"{name} is too large")


if __name__ == "__main__":
    unittest.main()
