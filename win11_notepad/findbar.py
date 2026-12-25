"""Floating Windows 11 Find & Replace Bar with scale/fade entrance & smooth Replace expansion."""
import re
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk
from .theme import ease_out_cubic, set_cairo_color, rounded_rect
from .menus import Win11PopupMenu, MenuItemSpec
from .i18n import tr
from . import icons


class _IconBtn(Gtk.DrawingArea):
    def __init__(self, draw_fn, get_palette_fn, on_click, size=(30, 28)):
        super().__init__()
        self.draw_fn = draw_fn
        self.get_palette = get_palette_fn
        self.on_click = on_click
        self.set_size_request(*size)
        self._hover = False
        self._pressed = False
        self.enabled = True
        self.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("enter-notify-event", lambda *_: self._set_hov(True))
        self.connect("leave-notify-event", lambda *_: self._set_hov(False))
        self.connect("button-press-event", self._on_press)
        self.connect("button-release-event", self._on_release)

    def _set_hov(self, v):
        self._hover = v
        if not v:
            self._pressed = False
        self.queue_draw()
        return False

    def _on_press(self, w, e):
        if e.button == 1 and self.enabled:
            self._pressed = True
            self.queue_draw()
        return True

    def _on_release(self, w, e):
        was = self._pressed
        self._pressed = False
        self.queue_draw()
        if was and e.button == 1 and self.enabled:
            self.on_click()
        return True

    def _on_draw(self, w, cr):
        p = self.get_palette()
        aw, ah = w.get_allocated_width(), w.get_allocated_height()
        if self._pressed and self.enabled:
            set_cairo_color(cr, p["btn_pressed"])
            rounded_rect(cr, 0, 0, aw, ah, 4.0)
            cr.fill()
        elif self._hover and self.enabled:
            set_cairo_color(cr, p["btn_hover"])
            rounded_rect(cr, 0, 0, aw, ah, 4.0)
            cr.fill()
        col = p["text_primary"] if self.enabled else p["text_disabled"]
        self.draw_fn(cr, aw / 2.0, ah / 2.0, col)
        return False


class FindReplaceBar(Gtk.Box):
    """Centered floating Find & Replace card inside the editor overlay."""

    def __init__(self, win_ctrl):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.ctrl = win_ctrl
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.START)
        self.set_margin_top(12)
        self.set_size_request(660, -1)

        self._expanded = False
        self._matches = []   # list of (start_off, end_off)
        self._current_match = -1
        self._match_key = None   # tab and text revision the matches belong to
        self._anim_id = 0
        self._anim_alpha = 1.0

        self.card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.card.get_style_context().add_class("np-find-card")
        self.card.set_border_width(8)
        self.add(self.card)

        # Row 1: Chevron | Find Entry + match count + search icon | Next | Prev | Options | Close
        row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.card.pack_start(row1, False, False, 0)

        self.btn_expand = _IconBtn(
            lambda cr, cx, cy, col: icons.draw_chevron(cr, cx, cy, "down" if self._expanded else "up", 3.8, col),
            lambda: self.ctrl.palette,
            self.toggle_replace,
            size=(28, 30),
        )
        row1.pack_start(self.btn_expand, False, False, 0)

        # Find input container (entry + count label + magnifying glass)
        find_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        row1.pack_start(find_box, True, True, 0)

        self.find_entry = Gtk.Entry()
        self.find_entry.set_placeholder_text("Localizar")
        self.find_entry.get_style_context().add_class("np-entry")
        self.find_entry.set_width_chars(34)
        self.find_entry.connect("changed", self._on_query_changed)
        self.find_entry.connect("activate", lambda *_: self.find_next())
        self.find_entry.connect("key-press-event", self._on_entry_key)
        find_box.pack_start(self.find_entry, True, True, 0)

        self.match_lbl = Gtk.Label(label="")
        self.match_lbl.set_margin_start(4)
        self.match_lbl.set_margin_end(4)
        find_box.pack_start(self.match_lbl, False, False, 0)

        self.btn_search = _IconBtn(icons.draw_search_glyph, lambda: self.ctrl.palette, self.find_next, size=(28, 28))
        find_box.pack_start(self.btn_search, False, False, 0)

        self.btn_next = _IconBtn(
            lambda cr, cx, cy, col: self._draw_arrow(cr, cx, cy, col, down=True),
            lambda: self.ctrl.palette,
            self.find_next,
            size=(30, 30),
        )
        self.btn_prev = _IconBtn(
            lambda cr, cx, cy, col: self._draw_arrow(cr, cx, cy, col, down=False),
            lambda: self.ctrl.palette,
            self.find_prev,
            size=(30, 30),
        )
        self.btn_opts = _IconBtn(icons.draw_sliders_glyph, lambda: self.ctrl.palette, self._open_options, size=(30, 30))
        self.btn_close = _IconBtn(
            lambda cr, cx, cy, col: icons.draw_close_x(cr, cx, cy, 4.2, col),
            lambda: self.ctrl.palette,
            self.close_bar,
            size=(30, 30),
        )
        row1.pack_start(self.btn_next, False, False, 0)
        row1.pack_start(self.btn_prev, False, False, 0)
        row1.pack_start(self.btn_opts, False, False, 0)
        row1.pack_start(self.btn_close, False, False, 0)

        # Row 2: Replace row (Revealer with 120ms smooth slide-down!)
        self.replace_revealer = Gtk.Revealer()
        self.replace_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.replace_revealer.set_transition_duration(120)
        self.card.pack_start(self.replace_revealer, False, False, 0)

        row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        row2.set_margin_start(34)
        self.replace_revealer.add(row2)

        self.replace_entry = Gtk.Entry()
        self.replace_entry.set_placeholder_text("Substituir")
        self.replace_entry.get_style_context().add_class("np-entry")
        self.replace_entry.connect("activate", lambda *_: self.replace_one())
        self.replace_entry.connect("key-press-event", self._on_entry_key)
        row2.pack_start(self.replace_entry, True, True, 0)

        self.btn_rep = Gtk.Button(label="Substituir")
        self.btn_rep.get_style_context().add_class("np-btn-sec")
        self.btn_rep.connect("clicked", lambda *_: self.replace_one())
        row2.pack_start(self.btn_rep, False, False, 0)

        self.btn_rep_all = Gtk.Button(label="Substituir tudo")
        self.btn_rep_all.get_style_context().add_class("np-btn-sec")
        self.btn_rep_all.connect("clicked", lambda *_: self.replace_all())
        row2.pack_start(self.btn_rep_all, False, False, 0)

        self.set_no_show_all(True)
        self.hide()
        self.refresh_language()

    def refresh_language(self):
        lang = self.ctrl.lang
        self.find_entry.set_placeholder_text(tr(lang, "find"))
        self.replace_entry.set_placeholder_text(tr(lang, "replace"))
        self.btn_rep.set_label(tr(lang, "replace"))
        self.btn_rep_all.set_label(tr(lang, "replace_all"))

    def _draw_arrow(self, cr, cx, cy, col, down=True):
        set_cairo_color(cr, col)
        cr.set_line_width(1.25)
        cr.set_line_cap(1)
        cr.set_line_join(1)
        if down:
            cr.move_to(cx, cy - 5.5); cr.line_to(cx, cy + 5.5)
            cr.move_to(cx - 4.0, cy + 1.5); cr.line_to(cx, cy + 5.5); cr.line_to(cx + 4.0, cy + 1.5)
        else:
            cr.move_to(cx, cy + 5.5); cr.line_to(cx, cy - 5.5)
            cr.move_to(cx - 4.0, cy - 1.5); cr.line_to(cx, cy - 5.5); cr.line_to(cx + 4.0, cy - 1.5)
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
        self.set_margin_top(4)

        def _tick():
            now = GLib.get_monotonic_time() // 1000
            p = min(1.0, (now - start_ms) / 167.0)
            e = ease_out_cubic(p)
            self.set_opacity(e)
            self.set_margin_top(int(4 + 8 * e))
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
        alloc = self.btn_opts.get_allocation()
        wx, wy = self.ctrl.get_position()
        tx, ty = self.btn_opts.translate_coordinates(self.ctrl, 0, 0)
        menu = Win11PopupMenu(self.ctrl, items, lambda: self.ctrl.palette, min_width=245)
        menu.show_at(wx + tx - 170, wy + ty - 110)

    def _clear_highlights(self):
        doc = self.ctrl.current_doc()
        if not doc:
            return
        tt = doc.buf.get_tag_table()
        for name in ("find_match", "find_match_active"):
            t = tt.lookup(name)
            if t:
                doc.buf.remove_tag(t, doc.buf.get_start_iter(), doc.buf.get_end_iter())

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
            self.match_lbl.set_text("")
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

        t_m = doc.buf.get_tag_table().lookup("find_match")
        for s, e in self._matches:
            if t_m:
                doc.buf.apply_tag(t_m, doc.buf.get_iter_at_offset(s), doc.buf.get_iter_at_offset(e))

        if not self._matches:
            self.match_lbl.set_text("0")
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
            self.match_lbl.set_text(f"{len(self._matches)}")

    def _select_match(self, idx: int):
        if not self._matches:
            return
        doc = self.ctrl.current_doc()
        if not doc:
            return
        self._current_match = idx % len(self._matches)
        s, e = self._matches[self._current_match]
        tt = doc.buf.get_tag_table()
        ta = tt.lookup("find_match_active")
        if ta:
            doc.buf.remove_tag(ta, doc.buf.get_start_iter(), doc.buf.get_end_iter())
            doc.buf.apply_tag(ta, doc.buf.get_iter_at_offset(s), doc.buf.get_iter_at_offset(e))
        it1 = doc.buf.get_iter_at_offset(s)
        it2 = doc.buf.get_iter_at_offset(e)
        doc.buf.select_range(it1, it2)
        self.ctrl.text_view.scroll_to_iter(it1, 0.2, False, 0.0, 0.5)
        self.match_lbl.set_text(f"{self._current_match + 1}/{len(self._matches)}")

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
