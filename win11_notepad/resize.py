"""Invisible resize handles along the edges and corners of the borderless window."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

E = Gdk.WindowEdge
A = Gtk.Align


class ResizeFrame(Gtk.Overlay):
    """Holds the window content with input-only handles stacked above its border.

    The tab bar, editor, scrollbar and status bar have their own GDK windows and cover
    the whole frame, so the toplevel never sees a press near its own border. These
    handles sit on top of them and carry the matching resize cursor.
    """

    THICK = 5        # left, right and bottom
    THICK_TOP = 4    # thinner, so the caption buttons and tabs keep their area
    CORNER = 16      # length of each arm of a corner handle

    CURSORS = {
        E.NORTH_WEST: "nw-resize", E.NORTH: "n-resize", E.NORTH_EAST: "ne-resize",
        E.WEST: "w-resize", E.EAST: "e-resize",
        E.SOUTH_WEST: "sw-resize", E.SOUTH: "s-resize", E.SOUTH_EAST: "se-resize",
    }

    def __init__(self, child: Gtk.Widget, on_press):
        super().__init__()
        self.on_press = on_press
        self.grips = []
        # One GDK window around the content keeps all of it below the handles, even
        # widgets that are shown later
        content = Gtk.EventBox()
        content.set_app_paintable(True)
        content.add(child)
        self.add(content)

        t, top, c = self.THICK, self.THICK_TOP, self.CORNER
        for edge, halign, valign, w, h in (
            (E.NORTH, A.FILL, A.START, -1, top),
            (E.SOUTH, A.FILL, A.END, -1, t),
            (E.WEST, A.START, A.FILL, t, -1),
            (E.EAST, A.END, A.FILL, t, -1),
            # Corners are two thin arms, so they do not cover the close button or the scrollbar
            (E.NORTH_WEST, A.START, A.START, c, top), (E.NORTH_WEST, A.START, A.START, t, c),
            (E.NORTH_EAST, A.END, A.START, c, top), (E.NORTH_EAST, A.END, A.START, t, c),
            (E.SOUTH_WEST, A.START, A.END, c, t), (E.SOUTH_WEST, A.START, A.END, t, c),
            (E.SOUTH_EAST, A.END, A.END, c, t), (E.SOUTH_EAST, A.END, A.END, t, c),
        ):
            grip = Gtk.EventBox()
            grip.set_visible_window(False)
            grip.set_above_child(True)
            grip.set_halign(halign)
            grip.set_valign(valign)
            grip.set_size_request(w, h)
            grip.set_no_show_all(True)
            grip.connect("realize", self._set_cursor, self.CURSORS[edge])
            grip.connect("button-press-event", self._pressed, edge)
            self.add_overlay(grip)
            self.grips.append((edge, grip))

    @staticmethod
    def _set_cursor(grip, name):
        # The overlay gives each of its children a GDK window of its own
        grip.get_window().set_cursor(Gdk.Cursor.new_from_name(grip.get_display(), name))

    def _pressed(self, _grip, event, edge):
        if event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            self.on_press(edge, event)
        return True

    def set_enabled(self, enabled: bool):
        for _, grip in self.grips:
            grip.set_visible(enabled)
