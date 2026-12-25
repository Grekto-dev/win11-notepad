"""Custom Windows 11 animated MenuFlyout (vertical reveal + fade, icons, submenus, table grid, top icon row)."""
import math
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo
from .theme import ease_out_cubic, set_cairo_color, rounded_rect, soft_shadow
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
        font_size: float = 14,
        height: int = 0,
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
        self.font_size = font_size
        self.height = height   # 0: the usual row height of the menu


class Win11PopupMenu(Gtk.Window):
    """Borderless RGBA popup menu with 150ms vertical slide/reveal animation."""

    PAD_X = 4          # space around the highlight of a row
    PAD_Y = 2
    TEXT_X = 15
    ICON_TEXT_X = 43   # when the menu has a column of icons or check marks
    ITEM_H = 32
    ITEM_SHORTCUT_H = 33
    SEP_H = 3
    COLUMN_GAP = 24
    TOP_BAR_H = 62
    TOP_CELL = 69
    GRID_CELL, GRID_PITCH_X, GRID_PITCH_Y = 30, 36, 34
    GRID_X, GRID_Y = 12, 35
    GRID_H = 213
    FONT = "Segoe UI Variable"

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
        item_height: int = 0,
        shortcuts_left: bool = False,
    ):
        super().__init__(type=Gtk.WindowType.POPUP)
        # Without a compositor the transparent area of the shadow would be a black frame
        self.SHADOW = 20 if self.get_screen().is_composited() else 0
        self.item_height = item_height
        self.shortcuts_left = shortcuts_left   # File aligns them in a column, the other menus at the right edge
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

    def _layout(self, text: str, size: float) -> Pango.Layout:
        layout = self.create_pango_layout(text)
        layout.set_font_description(Pango.FontDescription(f"{self.FONT} {size}px"))
        return layout

    def _measure(self, min_w: int):
        rows = [it for it in self.items if not it.separator]
        self.text_x = self.ICON_TEXT_X if any(it.checked or it.icon_fn for it in rows) else self.TEXT_X
        label_end = self.text_x + max((self._layout(it.label, it.font_size).get_pixel_size()[0] for it in rows), default=0)
        shortcut_w = max((self._layout(it.shortcut, 12).get_pixel_size()[0] for it in rows if it.shortcut), default=0)
        if shortcut_w:
            w = label_end + self.COLUMN_GAP + shortcut_w + 16
        elif any(it.submenu for it in rows):
            w = label_end + self.COLUMN_GAP
        else:
            w = label_end + self.TEXT_X
        if self.top_actions:
            w = max(w, len(self.top_actions) * self.TOP_CELL - 5)
        if self.table_grid_cb:
            w = max(w, self.GRID_X * 2 + 4 * self.GRID_PITCH_X + self.GRID_CELL)
        w = max(w, min_w)
        self.shortcut_x = w - 16 - shortcut_w

        row_h = self.item_height or (self.ITEM_SHORTCUT_H if shortcut_w else self.ITEM_H)
        y = self.PAD_Y
        if self.top_actions:
            y = self.TOP_BAR_H
        elif self.table_grid_cb:
            y = self.GRID_H
        rects = []
        for it in self.items:
            h = self.SEP_H if it.separator else (it.height or row_h)
            rects.append((y, y + h))
            y += h
        return int(w), int(y + self.PAD_Y), rects

    def show_at(self, root_x: int, root_y: int, grab: bool = True, center: bool = False, above: bool = False):
        """Open with the top left corner at the point; center and above align it around the point."""
        if center:
            root_x -= self.content_w // 2
        if above:
            root_y -= self.content_h
        disp = Gdk.Display.get_default()
        mon = disp.get_monitor_at_point(root_x, root_y) if disp else None
        if mon:
            geo = mon.get_geometry()
            if root_x + self.content_w > geo.x + geo.width - 8:
                root_x = max(geo.x + 4, geo.x + geo.width - self.content_w - 8)
            if root_y + self.content_h > geo.y + geo.height - 8:
                root_y = max(geo.y + 4, geo.y + geo.height - self.content_h - 8)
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
        if self.top_actions and y < self.TOP_BAR_H - 2:
            idx = int(x // (self.content_w / len(self.top_actions)))
            idx = idx if 0 <= idx < len(self.top_actions) else -1
            if idx != self._hover_top_idx or self._hover_idx != -1:
                self._hover_top_idx = idx
                self._hover_idx = -1
                self._close_submenu()
                self.da.queue_draw()
            return
        if self._hover_top_idx != -1:
            self._hover_top_idx = -1
            self.da.queue_draw()

        if self.table_grid_cb:
            col = int((x - self.GRID_X) // self.GRID_PITCH_X) + 1
            row = int((y - self.GRID_Y) // self.GRID_PITCH_Y) + 1
            cell = (col, row) if 1 <= col <= 5 and 1 <= row <= 5 else (0, 0)
            if cell != self._grid_hover:
                self._grid_hover = cell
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
            min_width=96,
            on_close_cb=None,
            lang=self.lang,
        )
        self._sub_win.show_at(wx + self.SHADOW + self.content_w - 4, wy + self.SHADOW + y1, grab=False)

    def _on_draw(self, widget, cr):
        p = self.get_palette()
        t = self._anim_t
        sx = self.SHADOW
        sy = self.SHADOW
        w = self.content_w
        h = self.content_h

        cr.save()
        vis_h = max(12.0, h * (0.25 + 0.75 * t))
        if self.SHADOW:
            soft_shadow(cr, sx, sy, w, vis_h, 8.0, p["is_dark"], alpha=t)

        rounded_rect(cr, sx, sy, w, vis_h, 8.0)
        cr.clip()

        cr.translate(sx, sy - (h - vis_h) * 0.15)
        set_cairo_color(cr, p["menu_bg"], alpha_mul=0.3 + 0.7 * t)
        cr.rectangle(0, 0, w, h)
        cr.fill()
        set_cairo_color(cr, p["menu_border"], alpha_mul=t)
        rounded_rect(cr, 0.5, 0.5, w - 1.0, h - 1.0, 7.5)
        cr.set_line_width(1.0)
        cr.stroke()

        if self.top_actions:
            self._draw_top_actions(cr, p, w)
        if self.table_grid_cb:
            self._draw_grid(cr, p, w)

        for i, it in enumerate(self.items):
            y1, y2 = self.item_rects[i]
            if it.separator:
                set_cairo_color(cr, p["menu_sep"])
                cr.rectangle(1, y1 + 1, w - 2, 1.0)
                cr.fill()
                continue

            hover = i == self._hover_idx and it.enabled
            if hover or it.radio_selected:
                set_cairo_color(cr, p["menu_item_hover"])
                rounded_rect(cr, self.PAD_X, y1 + 2, w - self.PAD_X * 2, (y2 - y1) - 4, 4.0)
                cr.fill()

            cy = (y1 + y2) / 2.0
            if it.radio_selected:
                set_cairo_color(cr, p["accent"])
                rounded_rect(cr, self.PAD_X, round(cy) - 8, 3.0, 16.0, 1.5)
                cr.fill()

            fg = p["text_primary"] if it.enabled else p["text_disabled"]
            if it.checked:
                icons.draw_checkmark_glyph(cr, self.TEXT_X + 6.5, round(cy) + 0.5, p["menu_shortcut"] if it.enabled else fg)
            elif it.icon_fn:
                cr.save()
                it.icon_fn(cr, self.TEXT_X + 8, round(cy), fg)
                cr.restore()

            layout = self._layout(it.label, it.font_size)
            _, lh = layout.get_pixel_size()
            set_cairo_color(cr, fg)
            dy = 1 if y2 - y1 == self.ITEM_SHORTCUT_H else 0
            cr.move_to(self.text_x, math.floor(cy - lh / 2.0) + dy)
            PangoCairo.show_layout(cr, layout)

            if it.shortcut:
                layout = self._layout(it.shortcut, 12)
                sw, lh = layout.get_pixel_size()
                set_cairo_color(cr, p["menu_shortcut"] if it.enabled else p["text_disabled"])
                shortcut_x = self.shortcut_x if self.shortcuts_left else w - 16 - sw
                cr.move_to(shortcut_x, math.floor(cy - lh / 2.0 + 1.5) + dy)
                PangoCairo.show_layout(cr, layout)

            if it.submenu:
                icons.draw_chevron(cr, w - 20.5, round(cy) - 0.5, "right", 4.5, p["menu_shortcut"] if it.enabled else fg)

        cr.restore()
        return False

    def _draw_top_actions(self, cr, p, w):
        """Row of icons with a caption, as in the context menu of the editor."""
        cell = w / len(self.top_actions)
        for idx, act in enumerate(self.top_actions):
            x = round(idx * cell)
            cx = round((idx + 0.5) * cell)
            if idx:
                set_cairo_color(cr, p["menu_sep"])
                cr.rectangle(x, 14, 1.0, 32.0)
                cr.fill()
            if idx == self._hover_top_idx and act.enabled:
                set_cairo_color(cr, p["menu_item_hover"])
                rounded_rect(cr, x + 4, 5, cell - 7, self.TOP_BAR_H - 12, 4.0)
                cr.fill()
            col = p["text_primary"] if act.enabled else p["text_disabled"]
            if act.icon_fn:
                cr.save()
                act.icon_fn(cr, cx, 20.0, col)
                cr.restore()
            layout = self._layout(act.label, 12)
            layout.set_ellipsize(Pango.EllipsizeMode.END)
            layout.set_width(int(min(cell - 16, layout.get_pixel_size()[0] + 1)) * Pango.SCALE)
            lw, _ = layout.get_pixel_size()
            set_cairo_color(cr, col)
            cr.move_to(round(cx - lw / 2.0), 33)
            PangoCairo.show_layout(cr, layout)
        set_cairo_color(cr, p["menu_sep"])
        cr.rectangle(1, self.TOP_BAR_H - 2, w - 2, 1.0)
        cr.fill()

    def _draw_grid(self, cr, p, w):
        cols, rows = self._grid_hover
        label = tr(self.lang, "insert_table")
        layout = self._layout(f"{label} ({cols}×{rows})" if cols else label, 12)
        set_cairo_color(cr, p["text_secondary"])
        cr.move_to(self.GRID_X, 11)
        PangoCairo.show_layout(cr, layout)
        for r in range(5):
            for c in range(5):
                active = c < cols and r < rows
                x = self.GRID_X + c * self.GRID_PITCH_X + 0.5
                y = self.GRID_Y + r * self.GRID_PITCH_Y + 0.5
                rounded_rect(cr, x, y, self.GRID_CELL - 1, self.GRID_CELL - 1, 3.5)
                set_cairo_color(cr, p["accent"] if active else p["grid_bg"], alpha_mul=0.3 if active else 1.0)
                cr.fill_preserve()
                set_cairo_color(cr, p["accent"] if active else p["grid_border"])
                cr.set_line_width(1.0)
                cr.stroke()
        set_cairo_color(cr, p["menu_sep"])
        cr.rectangle(1, self.GRID_H - 2, w - 2, 1.0)
        cr.fill()
