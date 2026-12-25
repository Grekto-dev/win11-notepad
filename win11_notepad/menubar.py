"""Windows 11 Command / Menu Bar (32px plus a separator: menus, formatting toolbar and utilities)."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk, Pango, PangoCairo
from .theme import set_cairo_color, rounded_rect
from .i18n import tr
from .tooltip import attach_tooltip
from . import icons


MENU_FONT = "Segoe UI Variable 14px"
# Toolbar buttons: id, width and space before it, in pixels
FORMAT_BUTTONS = (
    ("headings", 48, 0), ("lists", 48, 8), ("bold", 32, 5), ("italic", 32, 0), ("strike", 32, 0),
    ("link", 32, 0), ("table", 48, 3), ("clearfmt", 32, 5),
)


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

        attach_tooltip(self, self._tooltip_at)

        self._hover_id = None
        self._open_id = None
        self._overflow_ids = []
        self._items = []  # list of (id, x, y, w, h, kind)

    def set_open_item(self, item_id):
        self._open_id = item_id
        self._hover_id = item_id
        self.queue_draw()

    def _compute_items(self, w: int):
        items = []
        y = 0
        h = 32
        # Left menus: File, Edit, View
        x = 4
        lang = self.ctrl.lang
        for mid, lbl_key in (("arquivo", "menu_file"), ("editar", "menu_edit"), ("exibir", "menu_view")):
            layout = self.create_pango_layout(tr(lang, lbl_key))
            layout.set_font_description(Pango.FontDescription(MENU_FONT))
            bw = layout.get_pixel_size()[0] + 21
            items.append((mid, x, y, bw, h, "menu"))
            x += bw + 8

        # Right utility buttons: Writing tools, What's new, Settings
        rx = w - 7
        for uid, uw, gap in (("settings", 32, 2), ("whatsnew", 32, 8), ("writing", 48, 0)):
            rx -= uw
            items.append((uid, rx, y, uw, h, "util"))
            rx -= gap

        # Center formatting toolbar
        doc = self.ctrl.current_doc()
        show_fmt = (
            self.ctrl.config.get("formatting_enabled", True)
            and doc is not None
            and doc.mode != "markdown_syntax"
        )
        self._overflow_ids = []
        if show_fmt:
            total = sum(bw + gap for _, bw, gap in FORMAT_BUTTONS)
            left = x + 30
            right = rx - 14
            fx = max(left, min(round((w - total) / 2.0) + 1, right - total))
            cur = fx
            for i, (fid, fw, gap) in enumerate(FORMAT_BUTTONS):
                # Whatever does not fit moves to a "more" menu, which needs room itself
                room = right if i == len(FORMAT_BUTTONS) - 1 else right - 32
                if cur + gap + fw > room and cur + sum(b + g for _, b, g in FORMAT_BUTTONS[i:]) > right:
                    self._overflow_ids = [f[0] for f in FORMAT_BUTTONS[i:]]
                    if cur + 32 <= rx:
                        items.append(("overflow", cur, y, 32, h, "fmt"))
                    break
                items.append((fid, cur + gap, y, fw, h, "fmt"))
                cur += gap + fw

        self._items = items
        return items

    TIPS = {
        "headings": ("headings", ""), "lists": ("lists", ""), "bold": ("bold", "Ctrl+B"), "italic": ("italic", "Ctrl+I"),
        "strike": ("strike", "Ctrl+Shift+X"), "link": ("link", "Ctrl+K"), "table": ("table", ""), "clearfmt": ("clear_fmt", "ctrl_space"),
        "overflow": ("more_options", ""), "writing": ("writing_tools", ""), "whatsnew": ("whats_new", ""), "settings": ("settings", ""),
    }

    def _tooltip_at(self, x, y):
        hit = self._hit(x, y)
        if not hit or self._open_id or hit[0] not in self.TIPS:
            return None
        lang = self.ctrl.lang
        key, shortcut = self.TIPS[hit[0]]
        text = tr(lang, key)
        if shortcut:
            text += f" ({tr(lang, shortcut) if shortcut == 'ctrl_space' else shortcut})"
        return text, hit[1:5]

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
        self.ctrl.on_menubar_action(iid, (ix, iy + ih, iw), self._overflow_ids)
        return True

    def _on_draw(self, widget, cr):
        w = self.get_allocated_width()
        h = self.HEIGHT
        p = self.ctrl.palette

        # Seamless continuation of active tab
        set_cairo_color(cr, p["layer_bg"] if self.ctrl.looks_active else p["layer_inactive"])
        cr.rectangle(0, 0, w, h - 1)
        cr.fill()
        set_cairo_color(cr, p["menubar_sep"])
        cr.rectangle(0, h - 1, w, 1.0)
        cr.fill()

        items = self._compute_items(w)
        fmt_states = self.ctrl.get_formatting_states()
        ink = p["text_primary"]
        faint = p["text_muted"]

        for iid, ix, iy, iw, ih, kind in items:
            is_hov = (self._hover_id == iid)
            is_open = (self._open_id == iid)
            is_toggled = fmt_states.get(iid, False)

            if is_open or is_toggled or is_hov:
                set_cairo_color(cr, p["btn_pressed" if is_open else "btn_checked" if is_toggled else "btn_hover"])
                rounded_rect(cr, ix, iy, iw, ih, 4.0)
                cr.fill()

            cx = round(ix + iw / 2.0)
            cy = iy + ih / 2.0

            if kind == "menu":
                key_map = {"arquivo": "menu_file", "editar": "menu_edit", "exibir": "menu_view"}
                lbl = tr(self.ctrl.lang, key_map[iid])
                layout = PangoCairo.create_layout(cr)
                layout.set_font_description(Pango.FontDescription(MENU_FONT))
                layout.set_text(lbl, -1)
                lw, lh = layout.get_pixel_size()
                set_cairo_color(cr, ink)
                cr.move_to(ix + 10, round(cy - lh / 2.0))
                PangoCairo.show_layout(cr, layout)

            elif kind == "fmt":
                chevron_x = ix + 35.5
                if iid == "headings":
                    h_lbl = fmt_states.get("heading", "h1").upper()
                    if h_lbl == "BODY":
                        h_lbl = "H1"
                    layout = PangoCairo.create_layout(cr)
                    layout.set_font_description(Pango.FontDescription("Segoe UI Variable 15.5px"))
                    layout.set_text(h_lbl, -1)
                    _, lh = layout.get_pixel_size()
                    set_cairo_color(cr, ink)
                    cr.move_to(ix + 6.5, round(cy - lh / 2.0) - 0.5)
                    PangoCairo.show_layout(cr, layout)
                    icons.draw_chevron(cr, chevron_x, cy + 1.0, "down", 3.5, faint)
                elif iid == "lists":
                    icons.draw_bullet_list_glyph(cr, ix + 15, cy, ink)
                    icons.draw_chevron(cr, chevron_x, cy + 1.0, "down", 3.5, faint)
                elif iid == "bold":
                    layout = PangoCairo.create_layout(cr)
                    layout.set_font_description(Pango.FontDescription("Segoe UI Variable Bold 16px"))
                    layout.set_text("B", -1)
                    lw, lh = layout.get_pixel_size()
                    set_cairo_color(cr, ink)
                    cr.move_to(cx - lw / 2.0, round(cy - lh / 2.0) - 0.5)
                    PangoCairo.show_layout(cr, layout)
                elif iid == "italic":
                    icons.draw_italic_glyph(cr, cx, cy + 0.5, ink)
                elif iid == "strike":
                    icons.draw_strike_glyph(cr, cx, cy + 0.5, ink)
                elif iid == "link":
                    icons.draw_link_glyph(cr, cx, cy - 0.5, ink)
                elif iid == "table":
                    icons.draw_table_glyph(cr, ix + 15.5, cy + 0.5, ink)
                    icons.draw_chevron(cr, chevron_x, cy + 1.0, "down", 3.5, faint)
                elif iid == "clearfmt":
                    icons.draw_clear_format_glyph(cr, cx, cy, ink)
                elif iid == "overflow":
                    set_cairo_color(cr, ink)
                    for dx in (-4.0, 0.0, 4.0):
                        cr.new_sub_path()
                        cr.arc(cx + dx, cy, 1.25, 0, 6.28318)
                        cr.fill()

            elif kind == "util":
                if iid == "writing":
                    icons.draw_writing_tools_glyph(cr, ix + 15, cy, ink)
                    icons.draw_chevron(cr, ix + 36.5, cy + 1.0, "down", 3.5, faint)
                elif iid == "whatsnew":
                    icons.draw_megaphone_glyph(cr, cx, cy, ink)
                elif iid == "settings":
                    icons.draw_gear_glyph(cr, cx, cy, ink)

        return False
