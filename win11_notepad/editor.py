"""Text view with Windows line spacing and selection painting."""
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango
from .theme import set_cairo_color


def font_extra_leading(metrics: Pango.FontMetrics) -> int:
    """Line gap of the font in pixels. Windows adds it above each line and GTK ignores it."""
    gap = metrics.get_height() - metrics.get_ascent() - metrics.get_descent()
    return max(0, round(gap / Pango.SCALE))


class EditorView(Gtk.TextView):
    """GTK paints a selected line break up to the window edge; here it is one character wide."""

    NEWLINE_W = 8

    def __init__(self, get_palette_fn):
        super().__init__()
        self.get_palette = get_palette_fn

    def do_draw_layer(self, layer, cr):
        if layer == Gtk.TextViewLayer.ABOVE_TEXT:
            right = self.get_visible_rect().x + self.get_allocated_width()
            set_cairo_color(cr, self.get_palette()["editor_bg"])
            for x, y, w, h, row_end in self.selection_rects():
                if row_end:
                    cr.rectangle(x + w, y, max(0, right - x - w), h)
            cr.fill()

    def selection_rects(self) -> list:
        """Selected rows on screen as (x, y, w, h, goes past the end of the row), in buffer coordinates."""
        buf = self.get_buffer()
        bounds = buf.get_selection_bounds()
        if not bounds:
            return []
        start, end = bounds
        view = self.get_visible_rect()
        first = self.get_line_at_y(view.y)[0]
        if first.compare(start) > 0:
            start = first
        rects = []
        it = start.copy()
        while it.compare(end) < 0:
            top, height = self.get_line_yrange(it)
            if top > view.y + view.height:
                break
            loc = self.get_iter_location(it)
            row_end = it.copy()
            if not row_end.ends_line():
                self.forward_display_line_end(row_end)
            last_row = row_end.ends_line()   # last display line of the paragraph
            nxt = row_end.copy()
            if last_row:
                if not nxt.forward_line():
                    nxt = end.copy()
            else:
                nxt.forward_char()
            past_end = row_end.compare(end) < 0
            stop_loc = self.get_iter_location(row_end if past_end else end)
            x0, x1 = loc.x, stop_loc.x
            if past_end:
                x1 += self.NEWLINE_W if last_row else stop_loc.width
            y0 = top if self._in_first_row(it) else loc.y
            y1 = top + height if last_row else loc.y + loc.height
            if x1 != x0:
                rects.append((min(x0, x1), y0, abs(x1 - x0), y1 - y0, past_end))
            it = nxt
        return rects

    def _in_first_row(self, it) -> bool:
        row = it.copy()
        if not row.starts_line() and not self.starts_display_line(row):
            self.backward_display_line_start(row)
        return row.starts_line()
