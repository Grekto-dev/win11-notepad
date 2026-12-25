"""Fluent text box: clear button, optional extra button and a hint that stays while focused."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk, PangoCairo
from .theme import set_cairo_color, rounded_rect
from . import icons


class IconButton(Gtk.DrawingArea):
    """Small flat button that draws its own icon."""

    def __init__(self, draw_fn, get_palette_fn, on_click, size=(32, 32), color_key="text_primary"):
        super().__init__()
        self.draw_fn = draw_fn
        self.get_palette = get_palette_fn
        self.on_click = on_click
        self.color_key = color_key
        self.set_size_request(*size)
        self.set_valign(Gtk.Align.CENTER)
        self._hover = False
        self._pressed = False
        self.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("enter-notify-event", lambda *_: self._set_hover(True))
        self.connect("leave-notify-event", lambda *_: self._set_hover(False))
        self.connect("button-press-event", self._on_press)
        self.connect("button-release-event", self._on_release)
        self.connect("realize", lambda w: w.get_window().set_cursor(
            Gdk.Cursor.new_from_name(w.get_display(), "default")))

    def _set_hover(self, value):
        self._hover = value
        if not value:
            self._pressed = False
        self.queue_draw()
        return False

    def _on_press(self, _w, event):
        if event.button == 1:
            self._pressed = True
            self.queue_draw()
        return True

    def _on_release(self, _w, event):
        pressed, self._pressed = self._pressed, False
        self.queue_draw()
        if pressed and event.button == 1:
            self.on_click()
        return True

    def _on_draw(self, _w, cr):
        p = self.get_palette()
        w, h = self.get_allocated_width(), self.get_allocated_height()
        if self._hover:
            set_cairo_color(cr, p["btn_pressed" if self._pressed else "btn_hover"])
            rounded_rect(cr, 0, 0, w, h, 4.0)
            cr.fill()
        self.draw_fn(cr, w / 2.0, h / 2.0, p[self.color_key])
        return False


class FluentEntry(Gtk.Overlay):
    def __init__(self, get_palette_fn, placeholder: str = "", text: str = "", trailing: Gtk.Widget = None):
        super().__init__()
        self.get_palette = get_palette_fn
        self.placeholder = ""
        self.entry = Gtk.Entry(text=text)
        self.entry.set_width_chars(8)
        self.entry.get_style_context().add_class("np-entry")
        self.entry.connect_after("draw", self._draw_hint)
        self.entry.connect("changed", self._update)
        self.entry.connect("notify::has-focus", self._update)
        self.add(self.entry)

        buttons = Gtk.Box(spacing=2)
        buttons.set_halign(Gtk.Align.END)
        buttons.set_valign(Gtk.Align.CENTER)
        buttons.set_margin_end(4)
        self.info = Gtk.Label()
        self.info.set_margin_end(4)
        self.btn_clear = IconButton(
            lambda cr, x, y, col: icons.draw_close_x(cr, x, y, 4.0, col, lw=1.0),
            get_palette_fn, self._clear, size=(26, 24), color_key="text_secondary",
        )
        self.btn_clear.set_no_show_all(True)
        self.info.set_no_show_all(True)
        buttons.pack_start(self.info, False, False, 0)
        buttons.pack_start(self.btn_clear, False, False, 0)
        if trailing:
            buttons.pack_start(trailing, False, False, 0)
        self.add_overlay(buttons)
        self._buttons = buttons
        buttons.connect("size-allocate", lambda *_: self.entry.queue_draw())
        self.set_placeholder(placeholder)

    def set_placeholder(self, text: str):
        self.placeholder = text
        self.entry.get_accessible().set_name(text)
        self.entry.queue_draw()

    def set_info(self, text: str):
        """Muted note before the buttons, such as the number of matches."""
        self.info.set_text(text)
        self.info.set_visible(bool(text))
        if text:
            self.info.set_markup(
                f"<span font_desc='Segoe UI Variable 12px' foreground='{self.get_palette()['placeholder']}'>{text}</span>")

    def _clear(self):
        self.entry.set_text("")
        self.entry.grab_focus()

    def _update(self, *_):
        self.btn_clear.set_visible(self.entry.has_focus() and bool(self.entry.get_text()))

    def _draw_hint(self, entry, cr):
        # The placeholder of GTK disappears as soon as the box gets the focus, and its colour
        # comes from the desktop theme
        hint = self.placeholder
        if hint and not entry.get_text():
            x, y = entry.get_layout_offsets()
            layout = entry.create_pango_layout(hint)
            set_cairo_color(cr, self.get_palette()["placeholder"])
            cr.move_to(x, y)
            PangoCairo.show_layout(cr, layout)
        return False
