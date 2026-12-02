"""Custom Windows 11 animated overlay scrollbar (2px idle pill -> 12px track + arrows on hover)."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk
from .theme import ease_out_cubic, set_cairo_color, rounded_rect


class Win11ScrollOverlay(Gtk.Overlay):
    """Wraps a Gtk.TextView in a Gtk.ScrolledWindow with Win11 overlay scrollbars."""

    def __init__(self, text_view: Gtk.TextView, get_palette_fn):
        super().__init__()
        self.tv = text_view
        self.get_palette = get_palette_fn

        self.sw = Gtk.ScrolledWindow()
        self.sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.sw.add(text_view)
        # Hide native GTK scrollbars so our custom Cairo scrollbar renders cleanly
        vbar = self.sw.get_vscrollbar()
        hbar = self.sw.get_hscrollbar()
        if vbar:
            vbar.set_no_show_all(True)
            vbar.hide()
        if hbar:
            hbar.set_no_show_all(True)
            hbar.hide()
        self.add(self.sw)

        self.vadj = self.sw.get_vadjustment()
        self.vadj.connect("value-changed", lambda *_: self._redraw())
        self.vadj.connect("changed", lambda *_: self._redraw())

        # Overlay drawing area on the right edge (16px wide hit zone)
        self.bar = Gtk.DrawingArea()
        self.bar.set_size_request(16, -1)
        self.bar.set_halign(Gtk.Align.END)
        self.bar.set_valign(Gtk.Align.FILL)
        self.bar.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
        )
        self.bar.connect("draw", self._on_draw)
        self.bar.connect("enter-notify-event", self._on_enter)
        self.bar.connect("leave-notify-event", self._on_leave)
        self.bar.connect("motion-notify-event", self._on_motion)
        self.bar.connect("button-press-event", self._on_press)
        self.bar.connect("button-release-event", self._on_release)
        self.add_overlay(self.bar)
        self.set_overlay_pass_through(self.bar, False)

        self._hover = False
        self._dragging = False
        self._drag_start_y = 0.0
        self._drag_start_val = 0.0
        self._anim_t = 0.0       # 0.0 = thin 2px pill, 1.0 = expanded 12px track + arrows
        self._anim_target = 0.0
        self._anim_start = 0.0
        self._anim_start_ms = 0
        self._anim_id = 0

    def _redraw(self):
        self.bar.queue_draw()

    def _needs_vscroll(self) -> bool:
        upper = self.vadj.get_upper()
        page = self.vadj.get_page_size()
        return upper > page + 1.0

    def _start_anim(self, target: float):
        if target == self._anim_target:
            return
        self._anim_target = target
        self._anim_start = self._anim_t
        self._anim_start_ms = GLib.get_monotonic_time() // 1000
        if self._anim_id == 0:
            self._anim_id = GLib.timeout_add(16, self._tick_anim)

    def _tick_anim(self):
        now = GLib.get_monotonic_time() // 1000
        dur = 170.0
        p = min(1.0, (now - self._anim_start_ms) / dur)
        e = ease_out_cubic(p)
        self._anim_t = self._anim_start + (self._anim_target - self._anim_start) * e
        self._redraw()
        if p >= 1.0:
            self._anim_t = self._anim_target
            self._anim_id = 0
            return False
        return True

    def _on_enter(self, *_):
        self._hover = True
        self._start_anim(1.0)
        return False

    def _on_leave(self, *_):
        self._hover = False
        if not self._dragging:
            self._start_anim(0.0)
        return False

    def _thumb_geometry(self, h: int):
        upper = max(1.0, self.vadj.get_upper())
        page = max(1.0, self.vadj.get_page_size())
        val = self.vadj.get_value()
        arrow_pad = 16.0 * self._anim_t
        track_top = 4.0 + arrow_pad
        track_h = max(20.0, h - 8.0 - 2.0 * arrow_pad)
        thumb_h = max(28.0, track_h * min(1.0, page / upper))
        max_val = max(1e-6, upper - page)
        frac = max(0.0, min(1.0, val / max_val))
        thumb_y = track_top + frac * (track_h - thumb_h)
        return track_top, track_h, thumb_y, thumb_h

    def _on_press(self, widget, event):
        if event.button != 1 or not self._needs_vscroll():
            return False
        h = widget.get_allocated_height()
        track_top, track_h, thumb_y, thumb_h = self._thumb_geometry(h)
        y = event.y
        if y < track_top:
            self.vadj.set_value(max(0.0, self.vadj.get_value() - self.vadj.get_step_increment() * 3))
            return True
        if y > track_top + track_h:
            upper = self.vadj.get_upper() - self.vadj.get_page_size()
            self.vadj.set_value(min(upper, self.vadj.get_value() + self.vadj.get_step_increment() * 3))
            return True
        if thumb_y <= y <= thumb_y + thumb_h:
            self._dragging = True
            self._drag_start_y = y
            self._drag_start_val = self.vadj.get_value()
            return True
        # Click on track -> jump proportionally
        upper = self.vadj.get_upper() - self.vadj.get_page_size()
        frac = max(0.0, min(1.0, (y - track_top - thumb_h / 2.0) / max(1.0, track_h - thumb_h)))
        self.vadj.set_value(frac * upper)
        return True

    def _on_motion(self, widget, event):
        if not self._dragging:
            return False
        h = widget.get_allocated_height()
        _, track_h, _, thumb_h = self._thumb_geometry(h)
        dy = event.y - self._drag_start_y
        span = max(1.0, track_h - thumb_h)
        upper = max(0.0, self.vadj.get_upper() - self.vadj.get_page_size())
        self.vadj.set_value(max(0.0, min(upper, self._drag_start_val + (dy / span) * upper)))
        return True

    def _on_release(self, *_):
        self._dragging = False
        if not self._hover:
            self._start_anim(0.0)
        return False

    def _on_draw(self, widget, cr):
        if not self._needs_vscroll():
            return False
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        p = self.get_palette()
        t = self._anim_t

        # Track pill (fades in on hover)
        if t > 0.02:
            track_w = 12.0
            tx = w - track_w - 2.0
            set_cairo_color(cr, p["scroll_track"], alpha_mul=t)
            rounded_rect(cr, tx, 2.0, track_w, h - 4.0, 6.0)
            cr.fill()

            # Stepper triangles ▲ and ▼
            cx = tx + track_w / 2.0
            set_cairo_color(cr, p["text_muted"], alpha_mul=t)
            # Up arrow
            cr.move_to(cx, 7.5)
            cr.line_to(cx - 3.0, 11.5)
            cr.line_to(cx + 3.0, 11.5)
            cr.close_path()
            cr.fill()
            # Down arrow
            cr.move_to(cx, h - 7.5)
            cr.line_to(cx - 3.0, h - 11.5)
            cr.line_to(cx + 3.0, h - 11.5)
            cr.close_path()
            cr.fill()

        # Thumb (2px idle -> 6px hover)
        thumb_w = 2.0 + 4.0 * t
        rx = w - 5.0 - thumb_w / 2.0 if t > 0 else w - 4.0
        if t > 0.01:
            center_x = w - 8.0
            rx = center_x - thumb_w / 2.0
        else:
            rx = w - 4.0
        _, _, thumb_y, thumb_h = self._thumb_geometry(h)
        col = p["scroll_thumb_hover"] if (self._hover or self._dragging) else p["scroll_thumb"]
        set_cairo_color(cr, col)
        rounded_rect(cr, rx, thumb_y, thumb_w, thumb_h, thumb_w / 2.0)
        cr.fill()
        return False
