"""Floating Windows 11 Find & Replace Bar with scale/fade entrance & smooth Replace expansion."""
import re
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk
from .theme import ease_out_cubic, set_cairo_color, rounded_rect, soft_shadow
from .entry import FluentEntry, IconButton
from .menus import MenuItemSpec
from .i18n import tr
from . import icons


class FindReplaceBar(Gtk.Box):
    """Centered floating Find & Replace card inside the editor overlay."""

    WIDTH = 694
    TOP = 12
    SHADOW = 20   # room around the card, so the shadow is not cut off

    def __init__(self, win_ctrl):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.ctrl = win_ctrl
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.START)
        self.connect("draw", self._draw_card)

        self._expanded = False
        self._matches = []   # list of (start_off, end_off)
        self._current_match = -1
        self._match_key = None   # tab and text revision the matches belong to
        self._anim_id = 0

        # The event box keeps clicks on the card from reaching the text behind it
        self.card = Gtk.EventBox()
        self.card.set_visible_window(False)
        self.card.connect("button-press-event", lambda *_: True)
        self.card.set_margin_start(self.SHADOW)
        self.card.set_margin_end(self.SHADOW)
        self.card.set_margin_top(self.TOP)
        self.card.set_margin_bottom(self.SHADOW + 4)
        self.pack_start(self.card, False, False, 0)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_border_width(9)
        self.card.add(box)
        palette = lambda: self.ctrl.palette

        # Row 1: Chevron | text box | Next | Previous | Options | Close
        row1 = Gtk.Box(spacing=8)
        box.pack_start(row1, False, False, 0)
        self.btn_expand = IconButton(
            lambda cr, cx, cy, col: icons.draw_chevron(cr, cx - 1.5, cy - 0.5, "down" if self._expanded else "up", 5.0, col),
            palette, self.toggle_replace,
        )
        row1.pack_start(self.btn_expand, False, False, 0)

        self.btn_search = IconButton(icons.draw_search_glyph, palette, self.find_next, size=(28, 24), color_key="text_secondary")
        self.find_box = FluentEntry(palette, trailing=self.btn_search)
        self.find_entry = self.find_box.entry
        self.find_entry.connect("changed", self._on_query_changed)
        self.find_entry.connect("activate", lambda *_: self.find_next())
        self.find_entry.connect("key-press-event", self._on_entry_key)
        row1.pack_start(self.find_box, True, True, 0)

        self.btn_next = IconButton(lambda cr, x, y, col: self._draw_arrow(cr, x, y, col, down=True), palette, self.find_next)
        self.btn_prev = IconButton(lambda cr, x, y, col: self._draw_arrow(cr, x, y, col, down=False), palette, self.find_prev)
        self.btn_opts = IconButton(icons.draw_sliders_glyph, palette, self._open_options)
        self.btn_close = IconButton(lambda cr, x, y, col: icons.draw_close_x(cr, x, y, 5.0, col, lw=1.0), palette, self.close_bar)
        for b in (self.btn_next, self.btn_prev, self.btn_opts, self.btn_close):
            row1.pack_start(b, False, False, 0)

        # Row 2: Replace text box | Replace | Replace all
        self.replace_revealer = Gtk.Revealer()
        self.replace_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.replace_revealer.set_transition_duration(120)
        self.replace_revealer.connect("size-allocate", lambda *_: self.queue_draw())
        box.pack_start(self.replace_revealer, False, False, 0)

        row2 = Gtk.Box(spacing=10)
        row2.set_margin_top(8)
        row2.set_margin_start(40)
        self.replace_revealer.add(row2)
        self.replace_box = FluentEntry(palette)
        self.replace_entry = self.replace_box.entry
        self.replace_entry.connect("activate", lambda *_: self.replace_one())
        self.replace_entry.connect("key-press-event", self._on_entry_key)
        row2.pack_start(self.replace_box, True, True, 0)
        self.btn_rep = Gtk.Button()
        self.btn_rep.connect("clicked", lambda *_: self.replace_one())
        self.btn_rep_all = Gtk.Button()
        self.btn_rep_all.connect("clicked", lambda *_: self.replace_all())
        for b, w in ((self.btn_rep, 90), (self.btn_rep_all, 116)):
            b.get_style_context().add_class("np-btn-sec")
            b.set_size_request(w, 32)
            row2.pack_start(b, False, False, 0)

        self.set_no_show_all(True)
        self.hide()
        self.refresh_language()

    def do_get_preferred_width(self):
        """Take the measured width, or less when the window is narrower."""
        minimum, _ = Gtk.Box.do_get_preferred_width(self)
        return minimum, max(minimum, self.WIDTH + 2 * self.SHADOW)

    def _draw_card(self, _w, cr):
        p = self.ctrl.palette
        a = self.card.get_allocation()
        own = self.get_allocation()
        x, y = a.x - own.x, a.y - own.y
        soft_shadow(cr, x, y, a.width, a.height, 8.0, p["is_dark"], alpha=0.8)
        set_cairo_color(cr, p["flyout_bg"])
        rounded_rect(cr, x, y, a.width, a.height, 8.0)
        cr.fill()
        set_cairo_color(cr, p["flyout_border"])
        cr.set_line_width(1.0)
        rounded_rect(cr, x + 0.5, y + 0.5, a.width - 1.0, a.height - 1.0, 7.5)
        cr.stroke()
        return False

    def refresh_language(self):
        lang = self.ctrl.lang
        self.find_box.set_placeholder(tr(lang, "find"))
        self.replace_box.set_placeholder(tr(lang, "replace"))
        for btn, key, shortcut in (
            (self.btn_next, "find_next", "F3"), (self.btn_prev, "find_prev", "Shift+F3"),
            (self.btn_opts, "more_options", ""), (self.btn_close, "close", "Esc"),
        ):
            btn.set_tooltip_text(tr(lang, key) + (f" ({shortcut})" if shortcut else ""))
        self.btn_rep.set_label(tr(lang, "replace"))
        self.btn_rep_all.set_label(tr(lang, "replace_all"))

    def _draw_arrow(self, cr, cx, cy, col, down=True):
        d = 1 if down else -1
        set_cairo_color(cr, col)
        cr.set_line_width(1.0)
        cr.set_line_cap(1)
        cr.set_line_join(1)
        cr.move_to(cx + 0.5, cy - 7.5 * d)
        cr.line_to(cx + 0.5, cy + 7.5 * d)
        cr.move_to(cx - 6.5, cy + 0.5 * d)
        cr.line_to(cx + 0.5, cy + 7.5 * d)
        cr.line_to(cx + 7.5, cy + 0.5 * d)
        cr.stroke()

    def _on_entry_key(self, widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.close_bar()
            return True
        return False

    def open_bar(self, replace: bool = False):
        doc = self.ctrl.current_doc()
        if doc:
            bounds = doc.buf.get_selection_bounds()
            if bounds:
                sel = doc.buf.get_text(bounds[0], bounds[1], True)
                if sel and "\n" not in sel and len(sel) < 120:
                    self.find_entry.set_text(sel)
        self._expanded = replace
        self.replace_revealer.set_reveal_child(replace)
        self.btn_expand.queue_draw()

        self.set_no_show_all(False)
        self.show_all()
        if not replace:
            self.replace_revealer.set_reveal_child(False)
        self.set_no_show_all(True)

        # 167ms fade + slight top slide entrance
        if self._anim_id:
            GLib.source_remove(self._anim_id)
        start_ms = GLib.get_monotonic_time() // 1000
        self.set_opacity(0.0)
        self.card.set_margin_top(self.TOP - 8)

        def _tick():
            now = GLib.get_monotonic_time() // 1000
            p = min(1.0, (now - start_ms) / 167.0)
            e = ease_out_cubic(p)
            self.set_opacity(e)
            self.card.set_margin_top(int(self.TOP - 8 + 8 * e))
            if p >= 1.0:
                self._anim_id = 0
                return False
            return True

        self._anim_id = GLib.timeout_add(16, _tick)
        self.find_entry.grab_focus()
        self.find_entry.select_region(0, -1)
        self.refresh_matches(jump=False)

    def close_bar(self):
        self._clear_highlights()
        self.hide()
        self.ctrl.text_view.grab_focus()

    def toggle_replace(self):
        self._expanded = not self._expanded
        self.replace_revealer.set_reveal_child(self._expanded)
        self.btn_expand.queue_draw()

    def _open_options(self):
        cfg = self.ctrl.config
        mc = cfg.get("find_match_case", False)
        ww = cfg.get("find_whole_word", False)
        wr = cfg.get("find_wrap_around", True)

        def toggle_mc():
            cfg.set("find_match_case", not mc)
            self.refresh_matches(jump=False)

        def toggle_ww():
            cfg.set("find_whole_word", not ww)
            self.refresh_matches(jump=False)

        def toggle_wr():
            cfg.set("find_wrap_around", not wr)

        lang = self.ctrl.lang
        items = [
            MenuItemSpec(tr(lang, "match_case"), checked=mc, callback=toggle_mc),
            MenuItemSpec(tr(lang, "whole_word"), checked=ww, callback=toggle_ww),
            MenuItemSpec(tr(lang, "wrap_around"), checked=wr, callback=toggle_wr),
        ]
        x, y = self.btn_opts.translate_coordinates(self.ctrl, self.btn_opts.get_allocated_width() / 2, 0)
        self.ctrl._popup_menu((x, y - 4), items, center=True, above=True)

    def _clear_highlights(self):
        doc = self.ctrl.current_doc()
        if not doc:
            return
        doc.buf.remove_tag_by_name("find_match", doc.buf.get_start_iter(), doc.buf.get_end_iter())

    def _on_query_changed(self, *_):
        self.refresh_matches(jump=True)

    def refresh_matches(self, jump: bool = False):
        self._clear_highlights()
        self._matches = []
        self._current_match = -1
        query = self.find_entry.get_text()
        doc = self.ctrl.current_doc()
        self._match_key = self._doc_key()
        if not doc or not query:
            self.find_box.set_info("")
            return

        text = doc.get_text()
        flags = 0 if self.ctrl.config.get("find_match_case", False) else re.IGNORECASE
        pat_str = re.escape(query)
        if self.ctrl.config.get("find_whole_word", False):
            pat_str = r"\b" + pat_str + r"\b"
        try:
            pat = re.compile(pat_str, flags)
            self._matches = [(m.start(), m.end()) for m in pat.finditer(text)]
        except re.error:
            self._matches = []

        for i in range(len(self._matches)):
            self._mark_match(i, True)

        if not self._matches:
            self.find_box.set_info("0")
            return

        if jump:
            cur_off = doc.buf.get_iter_at_mark(doc.buf.get_insert()).get_offset()
            idx = 0
            for i, (s, e) in enumerate(self._matches):
                if s >= cur_off:
                    idx = i
                    break
            self._select_match(idx)
        else:
            self.find_box.set_info(f"{len(self._matches)}")

    def _mark_match(self, idx: int, on: bool):
        doc = self.ctrl.current_doc()
        if doc and 0 <= idx < len(self._matches):
            a, b = (doc.buf.get_iter_at_offset(o) for o in self._matches[idx])
            (doc.buf.apply_tag_by_name if on else doc.buf.remove_tag_by_name)("find_match", a, b)

    def _select_match(self, idx: int):
        if not self._matches:
            return
        doc = self.ctrl.current_doc()
        if not doc:
            return
        # The current match shows as the selection, the others keep the highlight
        self._mark_match(self._current_match, True)
        self._current_match = idx % len(self._matches)
        self._mark_match(self._current_match, False)
        s, e = self._matches[self._current_match]
        it1 = doc.buf.get_iter_at_offset(s)
        it2 = doc.buf.get_iter_at_offset(e)
        doc.buf.select_range(it1, it2)
        self.ctrl.text_view.scroll_to_iter(it1, 0.2, False, 0.0, 0.5)
        self.find_box.set_info(f"{self._current_match + 1}/{len(self._matches)}")

    def _doc_key(self):
        doc = self.ctrl.current_doc()
        return (doc.tab_id, doc.revision) if doc else None

    def _stale(self) -> bool:
        """True when the text or the tab changed since the search, so offsets are wrong."""
        return not self._matches or self._match_key != self._doc_key()

    def find_next(self):
        if self._stale():
            self.refresh_matches(jump=True)
            return
        wrap = self.ctrl.config.get("find_wrap_around", True)
        if self._current_match + 1 >= len(self._matches):
            if not wrap:
                return
            self._select_match(0)
        else:
            self._select_match(self._current_match + 1)

    def find_prev(self):
        if self._stale():
            self.refresh_matches(jump=True)
            return
        wrap = self.ctrl.config.get("find_wrap_around", True)
        if self._current_match - 1 < 0:
            if not wrap:
                return
            self._select_match(len(self._matches) - 1)
        else:
            self._select_match(self._current_match - 1)

    def replace_one(self):
        doc = self.ctrl.current_doc()
        if not doc:
            return
        if self._stale():
            self.refresh_matches(jump=True)
            return
        if self._current_match < 0:
            self.find_next()
            return
        rep = self.replace_entry.get_text()
        s, e = self._matches[self._current_match]
        self._clear_highlights()
        with doc.undo_mgr.group():
            self._replace_range(doc, s, e, rep)
        doc.buf.place_cursor(doc.buf.get_iter_at_offset(s + len(rep)))
        self.refresh_matches(jump=True)

    @staticmethod
    def _replace_range(doc, start: int, end: int, new: str):
        """Swap a stretch of text, giving the new one the formatting of its first character."""
        buf = doc.buf
        tags = buf.get_iter_at_offset(start).get_tags()
        buf.delete(buf.get_iter_at_offset(start), buf.get_iter_at_offset(end))
        buf.insert(buf.get_iter_at_offset(start), new)
        for tag in tags:
            buf.apply_tag(tag, buf.get_iter_at_offset(start), buf.get_iter_at_offset(start + len(new)))

    def replace_all(self):
        doc = self.ctrl.current_doc()
        query = self.find_entry.get_text()
        if not doc or not query:
            return
        rep = self.replace_entry.get_text()
        text = doc.get_text()
        flags = 0 if self.ctrl.config.get("find_match_case", False) else re.IGNORECASE
        pat_str = re.escape(query)
        if self.ctrl.config.get("find_whole_word", False):
            pat_str = r"\b" + pat_str + r"\b"
        self._clear_highlights()
        with doc.undo_mgr.group():
            if doc.mode == "markdown_formatted":
                # set_text would drop the formatting of the whole document
                for m in reversed(list(re.finditer(pat_str, text, flags=flags))):
                    self._replace_range(doc, m.start(), m.end(), rep)
            else:
                new_text, n = re.subn(pat_str, lambda _: rep, text, flags=flags)
                if n > 0:
                    doc.buf.set_text(new_text)
        self.refresh_matches(jump=False)
