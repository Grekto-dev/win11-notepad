"""Windows 11 Command / Menu Bar (32px tall, Arquivo/Editar/Exibir + Formatting Toolbar + Utilities)."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk, Pango, PangoCairo
from .theme import set_cairo_color, rounded_rect
from .i18n import tr
from . import icons


class Win11MenuBar(Gtk.DrawingArea):
    HEIGHT = 33

    def __init__(self, win_ctrl):
        super().__init__()
        self.ctrl = win_ctrl
        self.set_size_request(-1, self.HEIGHT)
        self.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("leave-notify-event", self._on_leave)
        self.connect("button-press-event", self._on_press)

        self._hover_id = None
        self._open_id = None
        self._items = []  # list of (id, x, y, w, h, kind)

    def set_open_item(self, item_id):
        self._open_id = item_id
        self._hover_id = item_id
        self.queue_draw()

    def _compute_items(self, w: int):
        items = []
        y = 3
        h = 26
        # Left menus: File, Edit, View
        x = 12
        lang = self.ctrl.lang
        for mid, lbl_key in (("arquivo", "menu_file"), ("editar", "menu_edit"), ("exibir", "menu_view")):
            lbl = tr(lang, lbl_key)
            bw = len(lbl) * 7.5 + 22
            items.append((mid, x, y, bw, h, "menu"))
            x += bw + 6

        # Right utility buttons: Writing tools, What's new, Settings
        rx = w - 8
        for uid in ("settings", "whatsnew", "writing"):
            uw = 42 if uid == "writing" else 32
            rx -= uw
            items.append((uid, rx, y, uw, h, "util"))
            rx -= 2

        # Center formatting toolbar
        doc = self.ctrl.current_doc()
        show_fmt = (
            self.ctrl.config.get("formatting_enabled", True)
            and doc is not None
            and doc.mode != "markdown_syntax"
        )
        if show_fmt:
            fmt_specs = [
                ("headings", 46),
                ("lists", 46),
                ("bold", 30),
                ("italic", 30),
                ("strike", 30),
                ("link", 30),
                ("table", 44),
                ("clearfmt", 30),
            ]
            total_fw = sum(sw + 4 for _, sw in fmt_specs)
            left_bound = x + 18
            right_bound = rx - 14
            avail = right_bound - left_bound
            if avail >= 60:
                fx = max(left_bound, (w - total_fw) / 2.0)
                if fx + total_fw > right_bound:
                    fx = left_bound
                placed = []
                overflow = []
                cur_x = fx
                for fid, fw in fmt_specs:
                    if cur_x + fw <= right_bound - 34 or (cur_x + fw <= right_bound and not overflow):
                        placed.append((fid, cur_x, y, fw, h, "fmt"))
                        cur_x += fw + 4
                    else:
                        overflow.append(fid)
                if overflow and cur_x + 30 <= right_bound:
                    placed.append(("overflow", cur_x, y, 30, h, "fmt"))
                elif overflow and placed:
                    # replace last placed with overflow
                    overflow.insert(0, placed.pop()[0])
                    placed.append(("overflow", placed[-1][1] + placed[-1][3] + 4 if placed else fx, y, 30, h, "fmt"))
                self._overflow_ids = overflow
                items.extend(placed)
            else:
                self._overflow_ids = [s[0] for s in fmt_specs]
        else:
            self._overflow_ids = []

        self._items = items
        return items

    def _hit(self, x: float, y: float):
        for item in self._items:
            iid, ix, iy, iw, ih, kind = item
            if ix <= x <= ix + iw and iy <= y <= iy + ih:
                return item
        return None

    def _on_leave(self, *_):
        if self._hover_id is not None:
            self._hover_id = None
            self.queue_draw()
        return False

    def _on_motion(self, widget, event):
        hit = self._hit(event.x, event.y)
        nid = hit[0] if hit else None
        if nid != self._hover_id:
            self._hover_id = nid
            self.queue_draw()
        return False

    def _on_press(self, widget, event):
        if event.button != 1:
            return False
        hit = self._hit(event.x, event.y)
        if not hit:
            return False
        iid, ix, iy, iw, ih, kind = hit
        self.ctrl.on_menubar_action(iid, (ix, iy + ih), getattr(self, "_overflow_ids", []))
        return True

    def _on_draw(self, widget, cr):
        w = self.get_allocated_width()
        h = self.HEIGHT
        p = self.ctrl.palette

        # Seamless continuation of active tab
        set_cairo_color(cr, p["menubar_bg"])
        cr.rectangle(0, 0, w, h - 1)
        cr.fill()
        set_cairo_color(cr, p["menubar_sep"])
        cr.rectangle(0, h - 1, w, 1.0)
        cr.fill()

        items = self._compute_items(w)
        fmt_states = self.ctrl.get_formatting_states()

        for iid, ix, iy, iw, ih, kind in items:
            is_hov = (self._hover_id == iid)
            is_open = (self._open_id == iid)
            is_toggled = fmt_states.get(iid, False)

            if is_open or is_toggled:
                set_cairo_color(cr, p["btn_checked"])
                rounded_rect(cr, ix, iy, iw, ih, 4.0)
                cr.fill()
            elif is_hov:
                set_cairo_color(cr, p["btn_hover"])
                rounded_rect(cr, ix, iy, iw, ih, 4.0)
                cr.fill()

            cx = ix + iw / 2.0
            cy = iy + ih / 2.0

            if kind == "menu":
                key_map = {"arquivo": "menu_file", "editar": "menu_edit", "exibir": "menu_view"}
                lbl = tr(self.ctrl.lang, key_map[iid])
                layout = PangoCairo.create_layout(cr)
                layout.set_font_description(Pango.FontDescription("Segoe UI Variable 13px"))
                layout.set_text(lbl, -1)
                lw, lh = layout.get_pixel_size()
                set_cairo_color(cr, p["text_primary"])
                cr.move_to(ix + (iw - lw) / 2.0, cy - lh / 2.0)
                PangoCairo.show_layout(cr, layout)

            elif kind == "fmt":
                fg = p["accent"] if is_toggled else p["text_primary"]
                if iid == "headings":
                    h_lbl = fmt_states.get("heading", "h1").upper()
                    if h_lbl == "BODY":
                        h_lbl = "H1"
                    layout = PangoCairo.create_layout(cr)
                    layout.set_font_description(Pango.FontDescription("Segoe UI Variable SemiBold 12px"))
                    layout.set_text(h_lbl, -1)
                    lw, lh = layout.get_pixel_size()
                    set_cairo_color(cr, p["text_primary"])
                    cr.move_to(ix + 7, cy - lh / 2.0)
                    PangoCairo.show_layout(cr, layout)
                    icons.draw_chevron(cr, ix + iw - 10, cy, "down", 3.2, p["text_secondary"], lw=1.1)
                elif iid == "lists":
                    icons.draw_bullet_list_glyph(cr, ix + 15, cy, p["text_primary"])
                    icons.draw_chevron(cr, ix + iw - 10, cy, "down", 3.2, p["text_secondary"], lw=1.1)
                elif iid in ("bold", "italic", "strike"):
                    ch = {"bold": "B", "italic": "I", "strike": "S"}[iid]
                    layout = PangoCairo.create_layout(cr)
                    style_str = "Bold " if iid == "bold" else ("Italic " if iid == "italic" else "")
                    layout.set_font_description(Pango.FontDescription(f"Segoe UI Variable {style_str}14px"))
                    if iid == "strike":
                        attrs = Pango.AttrList()
                        attrs.insert(Pango.attr_strikethrough_new(True))
                        layout.set_attributes(attrs)
                    layout.set_text(ch, -1)
                    lw, lh = layout.get_pixel_size()
                    set_cairo_color(cr, fg)
                    cr.move_to(cx - lw / 2.0, cy - lh / 2.0)
                    PangoCairo.show_layout(cr, layout)
                elif iid == "link":
                    icons.draw_link_glyph(cr, cx, cy, p["text_primary"])
                elif iid == "table":
                    icons.draw_table_glyph(cr, ix + 14, cy, p["text_primary"])
                    icons.draw_chevron(cr, ix + iw - 10, cy, "down", 3.2, p["text_secondary"], lw=1.1)
                elif iid == "clearfmt":
                    icons.draw_clear_format_glyph(cr, cx, cy, p["text_primary"])
                elif iid == "overflow":
                    set_cairo_color(cr, p["text_primary"])
                    for dx in (-4.5, 0.0, 4.5):
                        cr.new_sub_path()
                        cr.arc(cx + dx, cy, 1.25, 0, 6.28318)
                        cr.fill()

            elif kind == "util":
                if iid == "writing":
                    icons.draw_writing_tools_glyph(cr, ix + 14, cy, p["text_primary"])
                    icons.draw_chevron(cr, ix + iw - 10, cy, "down", 3.2, p["text_secondary"], lw=1.1)
                elif iid == "whatsnew":
                    icons.draw_megaphone_glyph(cr, cx, cy, p["text_primary"])
                elif iid == "settings":
                    icons.draw_gear_glyph(cr, cx, cy, p["text_primary"])

        return False
