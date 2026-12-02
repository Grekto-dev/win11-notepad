"""Custom Windows 11 animated MenuFlyout (vertical reveal + fade, icons, submenus, table grid, top icon row)."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo
from .theme import ease_out_cubic, set_cairo_color, rounded_rect
from .i18n import tr
from . import icons


class MenuItemSpec:
    def __init__(
        self,
        label: str = "",
        shortcut: str = "",
        callback=None,
        enabled: bool = True,
        checked: bool = False,
        radio_selected: bool = False,
        submenu: list = None,
        separator: bool = False,
        icon_fn=None,
        badge: str = "",
        font_size: int = 13,
        font_bold: bool = False,
    ):
        self.label = label
        self.shortcut = shortcut
        self.callback = callback
        self.enabled = enabled
        self.checked = checked
        self.radio_selected = radio_selected
        self.submenu = submenu
        self.separator = separator
        self.icon_fn = icon_fn
        self.badge = badge
        self.font_size = font_size
        self.font_bold = font_bold


class Win11PopupMenu(Gtk.Window):
    """Borderless RGBA popup menu with 150ms vertical slide/reveal animation."""

    PAD_X = 6
    PAD_Y = 5
    SHADOW = 8
    ITEM_H = 32
    SEP_H = 9
    TOP_BAR_H = 54
    GRID_H = 166

    def __init__(
        self,
        parent_win: Gtk.Window,
        items: list,
        get_palette_fn,
        min_width: int = 210,
        top_actions: list = None,
        table_grid_cb=None,
        on_close_cb=None,
        on_outside_motion=None,
        lang: str = "en",
    ):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.parent_win = parent_win
        self.items = items
        self.get_palette = get_palette_fn
        self.top_actions = top_actions or []
        self.table_grid_cb = table_grid_cb
        self.on_close_cb = on_close_cb
        self.on_outside_motion = on_outside_motion
        self.lang = lang

        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_app_paintable(True)
        self.set_transient_for(parent_win)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)

        self._hover_idx = -1
        self._hover_top_idx = -1
        self._grid_hover = (0, 0)
        self._sub_win = None
        self._sub_owner_idx = -1
        self._anim_t = 0.0
        self._anim_start_ms = 0
        self._anim_id = 0
        self._closed = False
        self._grabbed = False

        self.content_w, self.content_h, self.item_rects = self._measure(min_width)
        self.win_w = self.content_w + self.SHADOW * 2
        self.win_h = self.content_h + self.SHADOW * 2
        self.set_default_size(self.win_w, self.win_h)
        self.set_size_request(self.win_w, self.win_h)

        self.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
        )

        self.da = Gtk.DrawingArea()
        self.da.connect("draw", self._on_draw)
        self.add(self.da)

        self.connect("key-press-event", self._on_key)
        self.connect("motion-notify-event", self._on_win_motion)
        self.connect("button-press-event", self._on_win_press)
        self.connect("button-release-event", self._on_win_release)

    def _measure(self, min_w: int):
        w = min_w
        y = self.PAD_Y
        rects = []
        if self.top_actions:
            w = max(w, len(self.top_actions) * 52 + 16)
            y += self.TOP_BAR_H
        if self.table_grid_cb:
            w = max(w, 200)
            y += self.GRID_H

        has_left_slot = any(it.checked or it.radio_selected or it.icon_fn for it in self.items if not it.separator)
        import cairo
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 10, 10)
        cr = cairo.Context(surf)
        for it in self.items:
            if it.separator:
                rects.append((y, y + self.SEP_H))
                y += self.SEP_H
                continue
            ih = max(self.ITEM_H, it.font_size + 18)
            rects.append((y, y + ih))
            y += ih
            layout = PangoCairo.create_layout(cr)
            fd = Pango.FontDescription(f"Segoe UI Variable {'Bold ' if it.font_bold else ''}{it.font_size}px")
            layout.set_font_description(fd)
            layout.set_text(it.label, -1)
            lw, _ = layout.get_pixel_size()
            sw = 0
            if it.shortcut:
                layout.set_font_description(Pango.FontDescription("Segoe UI Variable 12px"))
                layout.set_text(it.shortcut, -1)
                sw, _ = layout.get_pixel_size()
            extra = 34 if has_left_slot else 16
            badge_w = 46 if it.badge else 0
            arrow_w = 24 if it.submenu else 0
            needed = extra + lw + (32 + sw if sw else 18) + badge_w + arrow_w + self.PAD_X * 2
            w = max(w, needed)
        y += self.PAD_Y
        return int(w), int(y), rects

    def show_at(self, root_x: int, root_y: int, grab: bool = True):
        disp = Gdk.Display.get_default()
        mon = disp.get_monitor_at_point(root_x, root_y) if disp else None
        if mon:
            geo = mon.get_geometry()
            if root_x + self.content_w > geo.x + geo.width - 8:
                root_x = max(geo.x + 4, geo.x + geo.width - self.content_w - 8)
            if root_y + self.content_h > geo.y + geo.height - 8:
                root_y = max(geo.y + 4, root_y - self.content_h - 32)
        self.move(root_x - self.SHADOW, root_y - self.SHADOW)
        self.show_all()

        self._anim_t = 0.0
        self._anim_start_ms = GLib.get_monotonic_time() // 1000
        if self._anim_id == 0:
            self._anim_id = GLib.timeout_add(16, self._tick_anim)

        if grab:
            self._grabbed = True
            self.grab_add()
            seat = disp.get_default_seat() if disp else None
            if seat and self.get_window():
                seat.grab(
                    self.get_window(),
                    Gdk.SeatCapabilities.ALL,
                    False,
                    None,
                    None,
                    None,
                )

    def _tick_anim(self):
        if self._closed:
            self._anim_id = 0
            return False
        now = GLib.get_monotonic_time() // 1000
        p = min(1.0, (now - self._anim_start_ms) / 150.0)
        self._anim_t = ease_out_cubic(p)
        self.da.queue_draw()
        if p >= 1.0:
            self._anim_t = 1.0
            self._anim_id = 0
            return False
        return True

    def close_menu(self, notify_parent: bool = True):
        if self._closed:
            return
        self._closed = True
        if self._anim_id:
            GLib.source_remove(self._anim_id)
            self._anim_id = 0
        self._close_submenu()
        if self._grabbed:
            self._grabbed = False
            self.grab_remove()
            disp = Gdk.Display.get_default()
            seat = disp.get_default_seat() if disp else None
            if seat:
                seat.ungrab()
        self.destroy()
        if notify_parent and self.on_close_cb:
            self.on_close_cb()

    def _close_submenu(self):
        if self._sub_win and not self._sub_win._closed:
            self._sub_win.close_menu(notify_parent=False)
        self._sub_win = None
        self._sub_owner_idx = -1

    def _contains_root(self, x_root: float, y_root: float):
        wx, wy = self.get_position()
        cx = x_root - (wx + self.SHADOW)
        cy = y_root - (wy + self.SHADOW)
        inside = (0 <= cx <= self.content_w) and (0 <= cy <= self.content_h)
        return inside, cx, cy

    def _find_target_menu(self, x_root: float, y_root: float):
        if self._sub_win and not self._sub_win._closed:
            t, cx, cy = self._sub_win._find_target_menu(x_root, y_root)
            if t is not None:
                return t, cx, cy
        inside, cx, cy = self._contains_root(x_root, y_root)
        if inside:
            return self, cx, cy
        return None, 0.0, 0.0

    def _clear_hover(self):
        changed = (self._hover_idx != -1 or self._hover_top_idx != -1 or self._grid_hover != (0, 0))
        self._hover_idx = -1
        self._hover_top_idx = -1
        self._grid_hover = (0, 0)
        if changed:
            self.da.queue_draw()
        if self._sub_win and not self._sub_win._closed:
            self._sub_win._clear_hover()

    def _on_win_motion(self, widget, event):
        target, cx, cy = self._find_target_menu(event.x_root, event.y_root)
        if target is None:
            self._clear_hover()
            if self.on_outside_motion:
                self.on_outside_motion(event.x_root, event.y_root)
            return True
        if target is not self:
            self._hover_top_idx = -1
            if self._sub_owner_idx != self._hover_idx:
                self._hover_idx = self._sub_owner_idx
                self.da.queue_draw()
            target._handle_motion_local(cx, cy)
            return True
        if self._sub_win and not self._sub_win._closed:
            self._sub_win._clear_hover()
        self._handle_motion_local(cx, cy)
        return True

    def _on_win_press(self, widget, event):
        target, _, _ = self._find_target_menu(event.x_root, event.y_root)
        if target is None:
            self.close_menu()
            return True
        return True

    def _on_win_release(self, widget, event):
        if event.button != 1:
            return True
        target, cx, cy = self._find_target_menu(event.x_root, event.y_root)
        if target is None:
            return True
        target._handle_release_local(cx, cy, root_menu=self)
        return True

    def _on_key(self, widget, event):
        kv = event.keyval
        if kv == Gdk.KEY_Escape:
            self.close_menu()
            return True
        if kv == Gdk.KEY_Down:
            self._step_hover(1)
            return True
        if kv == Gdk.KEY_Up:
            self._step_hover(-1)
            return True
        if kv == Gdk.KEY_Return or kv == Gdk.KEY_KP_Enter:
            if 0 <= self._hover_idx < len(self.items):
                self._activate_item(self._hover_idx, root_menu=self)
            return True
        if kv == Gdk.KEY_Right and 0 <= self._hover_idx < len(self.items):
            if self.items[self._hover_idx].submenu:
                self._open_submenu(self._hover_idx)
            return True
        return False

    def _step_hover(self, delta: int):
        if not self.items:
            return
        idx = self._hover_idx
        for _ in range(len(self.items)):
            idx = (idx + delta) % len(self.items)
            it = self.items[idx]
            if not it.separator and it.enabled:
                self._hover_idx = idx
                self.da.queue_draw()
                return

    def _handle_motion_local(self, x: float, y: float):
        if self.top_actions and self.PAD_Y <= y <= self.PAD_Y + self.TOP_BAR_H - 6:
            bw = (self.content_w - 12) / len(self.top_actions)
            idx = int((x - 6) // bw) if 6 <= x <= self.content_w - 6 else -1
            if idx != self._hover_top_idx:
                self._hover_top_idx = idx
                self._hover_idx = -1
                self.da.queue_draw()
            return
        self._hover_top_idx = -1

        if self.table_grid_cb:
            gy0 = self.PAD_Y + 26
            cell = 24
            gap = 4
            gx0 = (self.content_w - (5 * cell + 4 * gap)) / 2.0
            if gx0 <= x <= gx0 + 5 * (cell + gap) and gy0 <= y <= gy0 + 5 * (cell + gap):
                col = max(1, min(5, int((x - gx0) // (cell + gap)) + 1))
                row = max(1, min(5, int((y - gy0) // (cell + gap)) + 1))
                if (col, row) != self._grid_hover:
                    self._grid_hover = (col, row)
                    self.da.queue_draw()
            elif self._grid_hover != (0, 0):
                self._grid_hover = (0, 0)
                self.da.queue_draw()

        new_idx = -1
        for i, (y1, y2) in enumerate(self.item_rects):
            if y1 <= y < y2 and not self.items[i].separator and self.items[i].enabled:
                new_idx = i
                break
        if new_idx != self._hover_idx:
            self._hover_idx = new_idx
            self.da.queue_draw()
            if 0 <= new_idx < len(self.items) and self.items[new_idx].submenu:
                self._open_submenu(new_idx)
            elif new_idx != self._sub_owner_idx:
                self._close_submenu()

    def _handle_release_local(self, x: float, y: float, root_menu):
        if self.top_actions and 0 <= self._hover_top_idx < len(self.top_actions):
            act = self.top_actions[self._hover_top_idx]
            if act.enabled and act.callback:
                cb = act.callback
                root_menu.close_menu()
                cb()
                return

        if self.table_grid_cb and self._grid_hover != (0, 0):
            cols, rows = self._grid_hover
            cb = self.table_grid_cb
            root_menu.close_menu()
            cb(cols, rows)
            return

        for i, (y1, y2) in enumerate(self.item_rects):
            if y1 <= y < y2:
                self._activate_item(i, root_menu=root_menu)
                return

    def _activate_item(self, idx: int, root_menu):
        it = self.items[idx]
        if it.separator or not it.enabled:
            return
        if it.submenu:
            self._open_submenu(idx)
            return
        cb = it.callback
        root_menu.close_menu()
        if cb:
            cb()

    def _open_submenu(self, idx: int):
        if self._sub_owner_idx == idx and self._sub_win and not self._sub_win._closed:
            return
        self._close_submenu()
        it = self.items[idx]
        if not it.submenu:
            return
        wx, wy = self.get_position()
        y1, _ = self.item_rects[idx]
        self._sub_owner_idx = idx
        self._sub_win = Win11PopupMenu(
            self.parent_win,
            it.submenu,
            self.get_palette,
            min_width=190,
            on_close_cb=None,
        )
        self._sub_win.show_at(wx + self.SHADOW + self.content_w - 4, wy + self.SHADOW + y1 - 4, grab=False)

    def _on_draw(self, widget, cr):
        p = self.get_palette()
        t = self._anim_t
        sx = self.SHADOW
        sy = self.SHADOW
        w = self.content_w
        h = self.content_h

        cr.save()
        for step in (6, 4, 2):
            cr.set_source_rgba(0, 0, 0, (0.14 if p["is_dark"] else 0.06) * t)
            rounded_rect(cr, sx - step * 0.5, sy + step * 0.6, w + step, h + step * 0.5, 9.0)
            cr.fill()

        vis_h = max(12.0, h * (0.25 + 0.75 * t))
        rounded_rect(cr, sx, sy, w, vis_h, 8.0)
        cr.clip()

        cr.translate(sx, sy - (h - vis_h) * 0.15)
        set_cairo_color(cr, p["menu_bg"], alpha_mul=0.3 + 0.7 * t)
        rounded_rect(cr, 0, 0, w, h, 8.0)
        cr.fill_preserve()
        set_cairo_color(cr, p["menu_border"], alpha_mul=t)
        cr.set_line_width(1.0)
        cr.stroke()

        if self.top_actions:
            bw = (w - 12) / len(self.top_actions)
            for idx, act in enumerate(self.top_actions):
                bx = 6 + idx * bw
                if idx == self._hover_top_idx and act.enabled:
                    set_cairo_color(cr, p["menu_item_hover"])
                    rounded_rect(cr, bx + 2, self.PAD_Y, bw - 4, self.TOP_BAR_H - 10, 4.0)
                    cr.fill()
                col = p["text_primary"] if act.enabled else p["text_disabled"]
                if act.icon_fn:
                    act.icon_fn(cr, bx + bw / 2.0, self.PAD_Y + 15, col)
                layout = PangoCairo.create_layout(cr)
                layout.set_font_description(Pango.FontDescription("Segoe UI Variable 10.5px"))
                layout.set_text(act.label, -1)
                lw, _ = layout.get_pixel_size()
                set_cairo_color(cr, col)
                cr.move_to(bx + (bw - lw) / 2.0, self.PAD_Y + 27)
                PangoCairo.show_layout(cr, layout)
            set_cairo_color(cr, p["menu_sep"])
            cr.rectangle(0, self.PAD_Y + self.TOP_BAR_H - 4, w, 1.0)
            cr.fill()

        if self.table_grid_cb:
            layout = PangoCairo.create_layout(cr)
            layout.set_font_description(Pango.FontDescription("Segoe UI Variable 12px"))
            hc, hr = self._grid_hover
            base_t = tr(self.lang, "insert_table")
            lbl = f"{base_t} ({hc}×{hr})" if hc else base_t
            layout.set_text(lbl, -1)
            set_cairo_color(cr, p["text_secondary"])
            cr.move_to(14, self.PAD_Y + 4)
            PangoCairo.show_layout(cr, layout)
            cell = 24
            gap = 4
            gx0 = (w - (5 * cell + 4 * gap)) / 2.0
            gy0 = self.PAD_Y + 26
            for r in range(1, 6):
                for c in range(1, 6):
                    cx = gx0 + (c - 1) * (cell + gap)
                    cy = gy0 + (r - 1) * (cell + gap)
                    active = (c <= hc and r <= hr)
                    if active:
                        set_cairo_color(cr, p["accent"], alpha_mul=0.25)
                        rounded_rect(cr, cx, cy, cell, cell, 3.0)
                        cr.fill_preserve()
                        set_cairo_color(cr, p["accent"])
                    else:
                        set_cairo_color(cr, p["input_border"])
                        rounded_rect(cr, cx, cy, cell, cell, 3.0)
                    cr.set_line_width(1.0)
                    cr.stroke()
            set_cairo_color(cr, p["menu_sep"])
            cr.rectangle(0, self.PAD_Y + self.GRID_H - 4, w, 1.0)
            cr.fill()

        has_left = any(it.checked or it.radio_selected or it.icon_fn for it in self.items if not it.separator)
        text_x = 38 if has_left else 16

        for i, it in enumerate(self.items):
            y1, y2 = self.item_rects[i]
            if it.separator:
                set_cairo_color(cr, p["menu_sep"])
                cr.rectangle(0, (y1 + y2) / 2.0, w, 1.0)
                cr.fill()
                continue

            if i == self._hover_idx and it.enabled:
                set_cairo_color(cr, p["menu_item_hover"])
                rounded_rect(cr, self.PAD_X, y1 + 1, w - self.PAD_X * 2, (y2 - y1) - 2, 4.0)
                cr.fill()

            cy = (y1 + y2) / 2.0
            if it.radio_selected:
                set_cairo_color(cr, p["accent"])
                rounded_rect(cr, self.PAD_X + 2, cy - 8, 3.0, 16.0, 1.5)
                cr.fill()

            fg = p["text_primary"] if it.enabled else p["text_disabled"]
            if it.checked:
                icons.draw_checkmark_glyph(cr, 20, cy, fg)
            elif it.icon_fn:
                it.icon_fn(cr, 20, cy, fg)

            layout = PangoCairo.create_layout(cr)
            layout.set_font_description(Pango.FontDescription(f"Segoe UI Variable {'Bold ' if it.font_bold else ''}{it.font_size}px"))
            layout.set_text(it.label, -1)
            lw, lh = layout.get_pixel_size()
            set_cairo_color(cr, fg)
            cr.move_to(text_x, cy - lh / 2.0)
            PangoCairo.show_layout(cr, layout)

            if it.badge:
                bx = text_x + lw + 8
                set_cairo_color(cr, p["accent"], alpha_mul=0.2)
                rounded_rect(cr, bx, cy - 9, 34, 18, 4.0)
                cr.fill()
                bl = PangoCairo.create_layout(cr)
                bl.set_font_description(Pango.FontDescription("Segoe UI Variable 10px"))
                bl.set_text(it.badge, -1)
                bw_, bh_ = bl.get_pixel_size()
                set_cairo_color(cr, p["accent"])
                cr.move_to(bx + (34 - bw_) / 2.0, cy - bh_ / 2.0)
                PangoCairo.show_layout(cr, bl)

            if it.shortcut:
                sl = PangoCairo.create_layout(cr)
                sl.set_font_description(Pango.FontDescription("Segoe UI Variable 12px"))
                sl.set_text(it.shortcut, -1)
                sw, sh = sl.get_pixel_size()
                set_cairo_color(cr, p["text_muted"] if it.enabled else p["text_disabled"])
                cr.move_to(w - 14 - sw, cy - sh / 2.0)
                PangoCairo.show_layout(cr, sl)

            if it.submenu:
                icons.draw_chevron(cr, w - 16, cy, "right", 3.5, p["text_muted"] if it.enabled else p["text_disabled"])

        cr.restore()
        return False
