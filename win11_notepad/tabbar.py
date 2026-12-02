"""Custom Windows 11 Title Bar + Tab Strip (41px tall, 8px top-rounded active tab, caption buttons)."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo
from .theme import ease_out_cubic, set_cairo_color, rounded_rect, top_rounded_rect
from .i18n import tr
from . import icons


class Win11TabBar(Gtk.DrawingArea):
    HEIGHT = 41
    TAB_TOP = 10
    TAB_MAX_W = 238
    TAB_MIN_W = 92
    CAPTION_W = 46
    CAPTION_H = 32
    NEW_TAB_W = 32

    def __init__(self, win_ctrl):
        super().__init__()
        self.ctrl = win_ctrl
        self.set_size_request(-1, self.HEIGHT)
        self.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("leave-notify-event", self._on_leave)
        self.connect("button-press-event", self._on_press)
        self.connect("button-release-event", self._on_release)

        self._hover_tab = -1
        self._hover_close = -1
        self._hover_new = False
        self._hover_cap = None    # "min" | "max" | "close" | "back"
        self._pressed_cap = None
        self._drag_tab_idx = -1
        self._drag_start_x = 0.0
        self._drag_moved = False

    def _caption_rects(self, w: int):
        if self.ctrl.use_system_title_bar:
            return {}
        cw, ch = self.CAPTION_W, self.CAPTION_H
        return {
            "close": (w - cw, 0, cw, ch),
            "max": (w - cw * 2, 0, cw, ch),
            "min": (w - cw * 3, 0, cw, ch),
        }

    def _compute_layout(self, w: int):
        tabs = self.ctrl.tabs
        left_start = 46.0  # 12px pad + 16px icon + 18px gap
        cap_space = 0 if self.ctrl.use_system_title_bar else self.CAPTION_W * 3
        right_limit = w - cap_space - self.NEW_TAB_W - 14
        avail = max(120.0, right_limit - left_start)
        count = max(1, sum(max(0.05, t.anim_width_scale) for t in tabs))
        base_w = min(self.TAB_MAX_W, max(self.TAB_MIN_W, avail / count))
        rects = []
        x = left_start
        for t in tabs:
            tw = base_w * t.anim_width_scale
            rects.append((x, self.TAB_TOP, tw, self.HEIGHT - self.TAB_TOP))
            x += tw
        new_btn = (x + 4, self.TAB_TOP + 2, 30, 27)
        return rects, new_btn

    def _on_leave(self, *_):
        self._hover_tab = -1
        self._hover_close = -1
        self._hover_new = False
        self._hover_cap = None
        self.queue_draw()
        return False

    def _on_motion(self, widget, event):
        w = self.get_allocated_width()
        x, y = event.x, event.y

        if self._drag_tab_idx >= 0 and (event.state & Gdk.ModifierType.BUTTON1_MASK):
            if abs(x - self._drag_start_x) > 10:
                self._drag_moved = True
                rects, _ = self._compute_layout(w)
                for idx, (tx, _, tw, _) in enumerate(rects):
                    if tx <= x <= tx + tw and idx != self._drag_tab_idx:
                        self.ctrl.reorder_tab(self._drag_tab_idx, idx)
                        self._drag_tab_idx = idx
                        self._drag_start_x = x
                        self.queue_draw()
                        break
            return False

        old = (self._hover_tab, self._hover_close, self._hover_new, self._hover_cap)
        self._hover_tab = -1
        self._hover_close = -1
        self._hover_new = False
        self._hover_cap = None

        if self.ctrl.in_settings:
            if 8 <= x <= 44 and 5 <= y <= 37:
                self._hover_cap = "back"
        else:
            rects, nb = self._compute_layout(w)
            for idx, (tx, ty, tw, th) in enumerate(rects):
                if tx <= x <= tx + tw and ty <= y <= ty + th:
                    self._hover_tab = idx
                    cx = tx + tw - 20
                    cy = ty + th / 2.0
                    if abs(x - cx) <= 11 and abs(y - cy) <= 11:
                        self._hover_close = idx
                    break
            if nb[0] <= x <= nb[0] + nb[2] and nb[1] <= y <= nb[1] + nb[3]:
                self._hover_new = True

        for name, (rx, ry, rw, rh) in self._caption_rects(w).items():
            if rx <= x <= rx + rw and ry <= y <= ry + rh:
                self._hover_cap = name
                break

        if old != (self._hover_tab, self._hover_close, self._hover_new, self._hover_cap):
            self.queue_draw()
        return False

    def _on_press(self, widget, event):
        w = self.get_allocated_width()
        x, y = event.x, event.y

        # Caption buttons
        for name, (rx, ry, rw, rh) in self._caption_rects(w).items():
            if rx <= x <= rx + rw and ry <= y <= ry + rh and event.button == 1:
                self._pressed_cap = name
                self.queue_draw()
                return True

        if self.ctrl.in_settings:
            if 8 <= x <= 44 and 5 <= y <= 37 and event.button == 1:
                self._pressed_cap = "back"
                self.queue_draw()
                return True
            if event.button == 1 and not self.ctrl.use_system_title_bar:
                if event.type == Gdk.EventType._2BUTTON_PRESS:
                    self.ctrl.toggle_maximize()
                else:
                    self.ctrl.begin_move_drag(event)
                return True
            return False

        rects, nb = self._compute_layout(w)
        # New tab '+' button
        if event.button == 1 and nb[0] <= x <= nb[0] + nb[2] and nb[1] <= y <= nb[1] + nb[3]:
            self.ctrl.new_tab()
            return True

        # Tab hits
        for idx, (tx, ty, tw, th) in enumerate(rects):
            if tx <= x <= tx + tw and ty <= y <= ty + th:
                if event.button == 2:
                    self.ctrl.close_tab(idx)
                    return True
                if event.button == 3:
                    self.ctrl.show_tab_context_menu(idx, event)
                    return True
                if event.button == 1:
                    cx = tx + tw - 20
                    cy = ty + th / 2.0
                    if abs(x - cx) <= 11 and abs(y - cy) <= 11:
                        self.ctrl.close_tab(idx)
                        return True
                    self.ctrl.select_tab(idx)
                    self._drag_tab_idx = idx
                    self._drag_start_x = x
                    self._drag_moved = False
                    return True

        # Empty titlebar drag / double-click maximize
        if event.button == 1 and not self.ctrl.use_system_title_bar:
            if event.type == Gdk.EventType._2BUTTON_PRESS:
                self.ctrl.toggle_maximize()
            else:
                self.ctrl.begin_move_drag(event)
            return True
        return False

    def _on_release(self, widget, event):
        self._drag_tab_idx = -1
        if event.button != 1 or not self._pressed_cap:
            self._pressed_cap = None
            return False
        cap = self._pressed_cap
        self._pressed_cap = None
        w = self.get_allocated_width()
        x, y = event.x, event.y
        if cap == "back" and 8 <= x <= 44 and 5 <= y <= 37:
            self.ctrl.close_settings()
        else:
            for name, (rx, ry, rw, rh) in self._caption_rects(w).items():
                if name == cap and rx <= x <= rx + rw and ry <= y <= ry + rh:
                    if cap == "min":
                        self.ctrl.iconify()
                    elif cap == "max":
                        self.ctrl.toggle_maximize()
                    elif cap == "close":
                        self.ctrl.request_close_window()
                    break
        self.queue_draw()
        return True

    def _on_draw(self, widget, cr):
        w = self.get_allocated_width()
        h = self.HEIGHT
        p = self.ctrl.palette
        focused = self.ctrl.is_active()

        # Titlebar backdrop
        set_cairo_color(cr, p["titlebar_bg"] if focused else p["titlebar_inactive"])
        cr.rectangle(0, 0, w, h)
        cr.fill()

        if self.ctrl.in_settings:
            # Back arrow + icon + Bloco de notas
            if self._hover_cap == "back":
                set_cairo_color(cr, p["btn_hover"])
                rounded_rect(cr, 8, 5, 34, 30, 4.0)
                cr.fill()
            icons.draw_back_arrow(cr, 25, 20, p["text_primary"])
            icons.draw_notepad_app_icon(cr, 50, 12, 16)
            layout = PangoCairo.create_layout(cr)
            layout.set_font_description(Pango.FontDescription("Segoe UI Variable 12.5px"))
            layout.set_text(tr(self.ctrl.lang, "app_title"), -1)
            _, lh = layout.get_pixel_size()
            set_cairo_color(cr, p["text_primary"] if focused else p["text_muted"])
            cr.move_to(74, 20 - lh / 2.0)
            PangoCairo.show_layout(cr, layout)
        else:
            # Notepad app icon on left (exact 1920x1080 Win11 measurement: x=16, y=16)
            icons.draw_notepad_app_icon(cr, 16, 16, 16)

            rects, nb = self._compute_layout(w)
            active_idx = self.ctrl.active_idx
            tabs = self.ctrl.tabs

            # Draw inactive tabs first, then active tab on top for crisp overlap
            for pass_active in (False, True):
                for idx, (tx, ty, tw, th) in enumerate(rects):
                    is_act = (idx == active_idx)
                    if is_act != pass_active or tw < 4:
                        continue
                    t = tabs[idx]
                    if is_act:
                        set_cairo_color(cr, p["tab_active_bg"])
                        top_rounded_rect(cr, tx, ty, tw, th + 1, 8.0)
                        cr.fill()
                    else:
                        if idx == self._hover_tab:
                            set_cairo_color(cr, p["tab_hover_bg"])
                            top_rounded_rect(cr, tx + 2, ty + 1, tw - 4, th - 3, 6.0)
                            cr.fill()
                        # Vertical divider between consecutive inactive tabs
                        if idx + 1 < len(tabs) and (idx + 1) != active_idx and idx != self._hover_tab and (idx + 1) != self._hover_tab:
                            set_cairo_color(cr, p["tab_divider"])
                            cr.rectangle(tx + tw - 1, ty + 7, 1.0, 16.0)
                            cr.fill()

                    # Title text
                    cr.save()
                    cr.rectangle(tx + 12, ty, max(10, tw - 44), th)
                    cr.clip()
                    layout = PangoCairo.create_layout(cr)
                    wt = "SemiBold " if is_act else ""
                    layout.set_font_description(Pango.FontDescription(f"Segoe UI Variable {wt}12px"))
                    layout.set_text(t.get_display_title(self.ctrl.lang), -1)
                    layout.set_ellipsize(Pango.EllipsizeMode.END)
                    layout.set_width(int(max(10, tw - 46) * Pango.SCALE))
                    _, lh = layout.get_pixel_size()
                    set_cairo_color(cr, p["text_primary"] if is_act else p["text_secondary"])
                    cr.move_to(tx + 14, ty + (th - lh) / 2.0)
                    PangoCairo.show_layout(cr, layout)
                    cr.restore()

                    # Modified dot or Close 'x'
                    if tw >= 64:
                        cx = tx + tw - 20
                        cy = ty + th / 2.0
                        if idx == self._hover_close:
                            set_cairo_color(cr, p["btn_hover"])
                            rounded_rect(cr, cx - 10, cy - 10, 20, 20, 4.0)
                            cr.fill()
                        show_dot = t.modified and (idx != self._hover_tab) and (idx != self._hover_close)
                        if show_dot:
                            set_cairo_color(cr, p["text_secondary"] if is_act else p["text_muted"])
                            cr.new_sub_path()
                            cr.arc(cx, cy, 3.0, 0, 6.28318)
                            cr.fill()
                        else:
                            if is_act or idx == self._hover_tab or idx == self._hover_close:
                                col = p["text_primary"] if is_act else p["text_secondary"]
                                icons.draw_close_x(cr, cx, cy, 3.6, col, lw=1.1)

            # '+' New Tab button
            nx, ny, nw, nh = nb
            if self._hover_new:
                set_cairo_color(cr, p["btn_hover"])
                rounded_rect(cr, nx, ny, nw, nh, 4.0)
                cr.fill()
            icons.draw_plus_glyph(cr, nx + nw / 2.0, ny + nh / 2.0, 4.5, p["text_secondary"])

        # Caption buttons (top-right)
        for name, (rx, ry, rw, rh) in self._caption_rects(w).items():
            hov = (self._hover_cap == name)
            prs = (self._pressed_cap == name)
            if name == "close":
                if prs:
                    set_cairo_color(cr, p["close_pressed"])
                    cr.rectangle(rx, ry, rw, rh)
                    cr.fill()
                elif hov:
                    set_cairo_color(cr, p["close_hover"])
                    cr.rectangle(rx, ry, rw, rh)
                    cr.fill()
                fg = "#ffffff" if (hov or prs) else (p["text_primary"] if focused else p["text_muted"])
                icons.draw_close_x(cr, rx + rw / 2.0, ry + rh / 2.0, 4.5, fg, lw=1.1)
            else:
                if prs:
                    set_cairo_color(cr, p["btn_pressed"])
                    cr.rectangle(rx, ry, rw, rh)
                    cr.fill()
                elif hov:
                    set_cairo_color(cr, p["btn_hover"])
                    cr.rectangle(rx, ry, rw, rh)
                    cr.fill()
                fg = p["text_primary"] if focused else p["text_muted"]
                if name == "min":
                    icons.draw_minimize_glyph(cr, rx + rw / 2.0, ry + rh / 2.0, fg)
                else:
                    icons.draw_maximize_glyph(cr, rx + rw / 2.0, ry + rh / 2.0, self.ctrl.is_maximized_state, fg)

        return False
