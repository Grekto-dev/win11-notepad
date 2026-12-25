"""Tooltips for widgets that draw several buttons on one surface."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk


def attach_tooltip(widget: Gtk.Widget, lookup):
    """lookup(x, y) returns (text, (x, y, w, h)) of the button under the pointer, or None."""

    def _query(w, x, y, _keyboard, tooltip):
        hit = lookup(x, y)
        if not hit:
            return False
        text, (rx, ry, rw, rh) = hit
        tooltip.set_text(text)
        area = Gdk.Rectangle()
        area.x, area.y, area.width, area.height = int(rx), int(ry), int(rw), int(rh)
        tooltip.set_tip_area(area)
        return True

    widget.set_has_tooltip(True)
    widget.connect("query-tooltip", _query)
