"""Clean-room vector icons (Cairo) matching Windows 11 Notepad geometry & SVG assets."""
import math
import os
import cairo
from .theme import set_cairo_color, rounded_rect

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
_APP_ICON_CACHE = {}


def _pen(cr: cairo.Context, color: str, lw: float = 1.0):
    cr.new_path()
    set_cairo_color(cr, color)
    cr.set_line_width(lw)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)


def _poly(cr: cairo.Context, cx: float, cy: float, *pts, close: bool = False):
    """Add a polyline given as offsets from the centre."""
    cr.move_to(cx + pts[0][0], cy + pts[0][1])
    for x, y in pts[1:]:
        cr.line_to(cx + x, cy + y)
    if close:
        cr.close_path()


def _circle(cr: cairo.Context, x: float, y: float, r: float):
    cr.new_sub_path()
    cr.arc(x, y, r, 0, 2 * math.pi)


def _sparkle(cr: cairo.Context, x: float, y: float, r: float):
    """Four-pointed star, filled by the caller."""
    k = r * 0.28
    cr.move_to(x, y - r)
    for px, py, qx, qy in ((k, -k, r, 0), (k, k, 0, r), (-k, k, -r, 0), (-k, -k, 0, -r)):
        cr.curve_to(x + px * 0.8, y + py * 0.8, x + px * 0.8, y + py * 0.8, x + qx, y + qy)
    cr.close_path()


def _load_app_icon_pixbuf(px: int):
    """Load and cache the incorporated Notepad_Win11.svg icon scaled cleanly to px."""
    px = max(1, int(px))
    if px in _APP_ICON_CACHE:
        return _APP_ICON_CACHE[px]
    from gi.repository import GdkPixbuf
    svg_path = os.path.join(ASSETS_DIR, "Notepad_Win11.svg")
    png_path = os.path.join(ASSETS_DIR, "notepad.png")
    pb = None
    for path in (svg_path, png_path):
        if os.path.exists(path):
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, px, px, True)
                break
            except Exception:
                pb = None
    _APP_ICON_CACHE[px] = pb
    return pb


def draw_notepad_app_icon(cr: cairo.Context, x: float, y: float, size: float):
    """Draw the incorporated Notepad_Win11.svg app icon centered in a size x size box."""
    px = max(1, int(round(size)))
    pb = _load_app_icon_pixbuf(px)
    if pb is None:
        return
    from gi.repository import Gdk
    cr.save()
    dx = (size - pb.get_width() * (size / px)) / 2.0
    dy = (size - pb.get_height() * (size / px)) / 2.0
    cr.translate(x + dx, y + dy)
    if abs(size - px) > 1e-6:
        s = size / px
        cr.scale(s, s)
    Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
    cr.paint()
    cr.restore()


def make_app_icon_pixbuf(size: int = 64):
    """Create a GdkPixbuf of the Notepad app icon for window/taskbar icon."""
    from gi.repository import Gdk
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surf)
    draw_notepad_app_icon(cr, 0, 0, float(size))
    return Gdk.pixbuf_get_from_surface(surf, 0, 0, size, size)


def make_app_icon_list():
    """Return multi-resolution GdkPixbuf list for sharp taskbar & alt-tab icons."""
    return [make_app_icon_pixbuf(sz) for sz in (16, 24, 32, 48, 64, 128)]


def draw_close_x(cr: cairo.Context, cx: float, cy: float, r: float, color: str, lw: float = 1.15):
    set_cairo_color(cr, color)
    cr.set_line_width(lw)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.move_to(cx - r, cy - r)
    cr.line_to(cx + r, cy + r)
    cr.move_to(cx + r, cy - r)
    cr.line_to(cx - r, cy + r)
    cr.stroke()


def draw_minimize_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.rectangle(round(cx - 4.0), round(cy), 10.0, 1.0)
    cr.fill()


def draw_maximize_glyph(cr: cairo.Context, cx: float, cy: float, maximized: bool, color: str):
    _pen(cr, color)
    x, y = round(cx - 5.0) + 0.5, round(cy - 5.0) + 0.5
    if not maximized:
        rounded_rect(cr, x, y, 9.0, 9.0, 1.5)
        cr.stroke()
        return
    rounded_rect(cr, x, y + 2.0, 7.0, 7.0, 1.5)
    cr.stroke()
    cr.move_to(x + 2.0, y)
    cr.line_to(x + 6.5, y)
    cr.arc(x + 6.5, y + 2.5, 2.5, -math.pi / 2, 0)
    cr.line_to(x + 9.0, y + 7.0)
    cr.stroke()


def draw_plus_glyph(cr: cairo.Context, cx: float, cy: float, r: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.0)
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.move_to(cx - r, cy)
    cr.line_to(cx + r, cy)
    cr.move_to(cx, cy - r)
    cr.line_to(cx, cy + r)
    cr.stroke()


def draw_chevron(cr: cairo.Context, cx: float, cy: float, direction: str, size: float, color: str, lw: float = 1.0):
    """Right-angled arrow head; size is half of its opening. direction: down, up, left or right."""
    _pen(cr, color, lw)
    h = size * 0.5
    pts = {
        "down": ((-size, -h), (0, h), (size, -h)), "up": ((-size, h), (0, -h), (size, h)),
        "right": ((-h, -size), (h, 0), (-h, size)), "left": ((h, -size), (-h, 0), (h, size)),
    }[direction]
    _poly(cr, cx, cy, *pts)
    cr.stroke()


def draw_back_arrow(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _poly(cr, cx, cy, (5.5, 0.0), (-5.5, 0.0))
    _poly(cr, cx, cy, (-1.0, -4.5), (-5.5, 0.0), (-1.0, 4.5))
    cr.stroke()


def draw_gear_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    """Settings gear: six rounded teeth around a small hub."""
    _pen(cr, color)
    outer, inner, half = 7.0, 5.0, math.radians(13)
    for i in range(6):
        a = math.radians(60 * i - 90)
        for ang, rad in ((a - half * 1.7, inner), (a - half, outer), (a + half, outer), (a + half * 1.7, inner)):
            x, y = cx + rad * math.cos(ang), cy + rad * math.sin(ang)
            if i == 0 and rad == inner and ang < a:
                cr.move_to(x, y)
            else:
                cr.line_to(x, y)
    cr.close_path()
    cr.stroke()
    _circle(cr, cx, cy, 1.8)
    cr.stroke()


def draw_search_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _circle(cr, cx - 1.0, cy - 1.0, 4.0)
    cr.stroke()
    _poly(cr, cx, cy, (2.0, 2.0), (5.0, 5.0))
    cr.stroke()


def draw_sliders_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    for y, knob in ((-4.0, 2.5), (5.0, -2.5)):
        _poly(cr, cx, cy, (-7.5, y), (knob - 2.0, y))
        _poly(cr, cx, cy, (knob + 2.0, y), (7.5, y))
        cr.stroke()
        _circle(cr, cx + knob, cy + y, 2.0)
        cr.stroke()


def draw_bullet_list_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    for dy in (-4.0, -0.5, 3.0):
        cr.rectangle(cx - 7.0, cy + dy - 0.25, 1.5, 1.5)
        cr.rectangle(cx - 3.5, cy + dy, 10.5, 1.0)
    cr.fill()


def draw_link_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    for side in (-1, 1):
        cr.save()
        cr.translate(cx, cy)
        cr.scale(side, 1)
        cr.new_sub_path()
        cr.move_to(1.5, -4.0)
        cr.line_to(3.0, -4.0)
        cr.arc(3.0, 0.0, 4.0, -math.pi / 2, math.pi / 2)
        cr.line_to(1.5, 4.0)
        cr.restore()
        cr.stroke()
    _poly(cr, cx, cy, (-3.0, 0.0), (3.0, 0.0))
    cr.stroke()


def draw_table_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    rounded_rect(cr, cx - 6.0, cy - 6.0, 12.0, 12.0, 2.0)
    _poly(cr, cx, cy, (-6.0, 0.0), (6.0, 0.0))
    _poly(cr, cx, cy, (0.0, -6.0), (0.0, 6.0))
    cr.stroke()


def draw_clear_format_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    # "Ab" cut short by an eraser
    _poly(cr, cx, cy, (-6.5, 1.8), (-3.6, -6.2), (-0.9, 1.0))
    _poly(cr, cx, cy, (-5.5, -1.0), (-1.7, -1.0))
    _poly(cr, cx, cy, (0.7, -6.4), (0.7, -0.8))
    cr.stroke()
    cr.arc(cx + 3.0, cy - 2.2, 2.3, math.pi * 1.05, math.pi * 2.2)
    cr.stroke()
    cr.save()
    cr.translate(cx + 2.6, cy + 2.9)
    cr.rotate(-math.pi / 4.0)
    rounded_rect(cr, -4.2, -2.4, 8.4, 4.8, 1.2)
    cr.move_to(-1.2, -2.4)
    cr.line_to(-1.2, 2.4)
    cr.restore()
    cr.stroke()
    _poly(cr, cx, cy, (2.6, 6.4), (6.2, 6.4))
    cr.stroke()


def draw_writing_tools_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _poly(cr, cx, cy, (-4.0, 6.0), (-3.2, 2.8), (3.6, -4.0))
    cr.curve_to(cx + 4.4, cy - 4.8, cx + 6.6, cy - 2.6, cx + 5.8, cy - 1.8)
    cr.line_to(cx - 0.9, cy + 5.0)
    cr.close_path()
    cr.stroke()
    _poly(cr, cx, cy, (-1.0, 2.9), (3.8, -1.9))
    cr.stroke()
    _sparkle(cr, cx - 3.9, cy - 4.0, 2.8)
    _sparkle(cr, cx - 1.6, cy + 0.2, 1.9)
    cr.fill()


def draw_megaphone_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _poly(cr, cx, cy, (-6.5, -2.0), (6.5, -6.0), (6.5, 5.5), (-6.5, 2.0), close=True)
    cr.stroke()
    cr.move_to(cx - 4.3, cy + 2.7)
    cr.curve_to(cx - 4.3, cy + 6.6, cx + 0.8, cy + 6.8, cx + 1.4, cy + 4.3)
    cr.stroke()


def draw_checkmark_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _poly(cr, cx, cy, (-4.5, 0.3), (-1.5, 3.3), (4.5, -3.0))
    cr.stroke()


def draw_trash_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _poly(cr, cx, cy, (-6.5, -5.0), (6.5, -5.0))
    _poly(cr, cx, cy, (-5.3, -5.0), (-4.2, 6.0), (-3.2, 7.0), (3.2, 7.0), (4.2, 6.0), (5.3, -5.0))
    _poly(cr, cx, cy, (-1.5, -2.0), (-1.5, 4.0))
    _poly(cr, cx, cy, (1.5, -2.0), (1.5, 4.0))
    cr.stroke()
    cr.arc(cx, cy - 5.0, 2.0, math.pi, 0)
    cr.stroke()


def draw_scissors_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    for side in (-1, 1):
        _circle(cr, cx + side * 4.0, cy + 4.5, 2.4)
        cr.stroke()
        _poly(cr, cx, cy, (side * 2.7, 2.4), (side * -4.0, -7.5))
        cr.stroke()


def draw_copy_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    rounded_rect(cr, cx - 1.5, cy - 6.5, 8.0, 11.0, 2.0)
    cr.stroke()
    cr.move_to(cx - 3.8, cy - 4.5)
    cr.curve_to(cx - 5.6, cy - 4.2, cx - 6.5, cy - 3.4, cx - 6.5, cy - 2.0)
    cr.line_to(cx - 6.5, cy + 3.5)
    cr.curve_to(cx - 6.5, cy + 5.6, cx - 5.4, cy + 6.5, cx - 3.5, cy + 6.5)
    cr.line_to(cx + 1.5, cy + 6.5)
    cr.stroke()


def draw_paste_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    cr.move_to(cx - 2.5, cy + 7.0)
    cr.line_to(cx - 5.0, cy + 7.0)
    cr.arc(cx - 5.0, cy + 5.5, 1.5, math.pi / 2, math.pi)
    cr.line_to(cx - 6.5, cy - 4.5)
    cr.arc(cx - 5.0, cy - 4.5, 1.5, math.pi, 1.5 * math.pi)
    cr.line_to(cx - 3.5, cy - 6.0)
    cr.move_to(cx + 2.5, cy - 6.0)
    cr.arc(cx + 4.0, cy - 4.5, 1.5, -math.pi / 2, 0)
    cr.stroke()
    rounded_rect(cr, cx - 3.5, cy - 7.5, 6.0, 2.5, 1.2)
    rounded_rect(cr, cx - 0.5, cy - 2.5, 7.5, 9.5, 1.5)
    cr.stroke()


def draw_italic_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _poly(cr, cx, cy, (-1.5, -6.0), (5.5, -6.0))
    _poly(cr, cx, cy, (-5.5, 6.0), (1.5, 6.0))
    _poly(cr, cx, cy, (2.2, -6.0), (-2.2, 6.0))
    cr.stroke()


def draw_strike_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    cr.move_to(cx + 4.3, cy - 3.6)
    cr.curve_to(cx + 3.8, cy - 5.2, cx + 2.2, cy - 6.0, cx, cy - 6.0)
    cr.curve_to(cx - 2.6, cy - 6.0, cx - 4.4, cy - 4.9, cx - 4.4, cy - 3.0)
    cr.curve_to(cx - 4.4, cy - 1.6, cx - 3.6, cy - 0.7, cx - 2.2, cy)
    cr.move_to(cx + 2.6, cy)
    cr.curve_to(cx + 3.9, cy + 0.8, cx + 4.6, cy + 1.7, cx + 4.6, cy + 3.0)
    cr.curve_to(cx + 4.6, cy + 4.9, cx + 2.7, cy + 6.0, cx, cy + 6.0)
    cr.curve_to(cx - 2.6, cy + 6.0, cx - 4.3, cy + 5.1, cx - 4.7, cy + 3.4)
    _poly(cr, cx, cy, (-5.8, 0.0), (5.8, 0.0))
    cr.stroke()


def draw_select_all_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.set_dash([2.5, 1.5], 1.0)
    rounded_rect(cr, cx - 7.5, cy - 7.5, 15.0, 15.0, 1.5)
    cr.stroke()
    cr.set_dash([])
    for dx in (-4.5, 1.5):
        for dy in (-4.5, 1.5):
            rounded_rect(cr, cx + dx, cy + dy, 3.0, 3.0, 0.8)
    cr.stroke()


def draw_undo_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _poly(cr, cx, cy, (-6.0, -7.0), (-6.0, -2.0), (-1.0, -2.0))
    cr.move_to(cx - 6.0, cy - 2.0)
    cr.line_to(cx - 2.0, cy - 5.6)
    cr.curve_to(cx + 0.6, cy - 7.8, cx + 6.0, cy - 7.0, cx + 6.4, cy - 2.6)
    cr.curve_to(cx + 6.6, cy - 0.6, cx + 5.6, cy + 0.8, cx + 4.4, cy + 2.0)
    cr.line_to(cx - 1.5, cy + 7.5)
    cr.stroke()


def draw_clock_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _circle(cr, cx, cy, 7.0)
    _poly(cr, cx, cy, (0.0, -4.0), (0.0, 0.5), (3.0, 0.5))
    cr.stroke()


def draw_palette_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    cr.move_to(cx + 0.8, cy + 3.4)
    cr.curve_to(cx + 0.2, cy + 5.0, cx + 1.0, cy + 7.2, cx + 3.0, cy + 7.0)
    cr.curve_to(cx + 6.2, cy + 6.6, cx + 7.6, cy + 2.6, cx + 7.0, cy - 0.8)
    cr.curve_to(cx + 6.2, cy - 5.2, cx + 2.0, cy - 7.6, cx - 2.0, cy - 6.8)
    cr.curve_to(cx - 5.6, cy - 6.0, cx - 7.6, cy - 2.6, cx - 7.0, cy + 0.2)
    cr.curve_to(cx - 6.4, cy + 2.6, cx - 4.2, cy + 2.2, cx - 2.4, cy + 1.8)
    cr.curve_to(cx - 0.6, cy + 1.4, cx + 1.4, cy + 1.8, cx + 0.8, cy + 3.4)
    cr.close_path()
    cr.stroke()
    for x, y in ((-3.6, -2.4), (-0.6, -4.2), (2.8, -3.0), (4.0, 0.4), (3.4, 3.6)):
        _circle(cr, cx + x, cy + y, 0.95)
    cr.fill()


def draw_font_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    """Small and large A, side by side."""
    _pen(cr, color)
    _poly(cr, cx, cy, (-7.0, 2.5), (-3.8, -6.5), (-1.6, -0.5))
    _poly(cr, cx, cy, (-5.8, -0.8), (-2.4, -0.8))
    _poly(cr, cx, cy, (-1.6, 7.0), (2.8, -4.5), (7.2, 7.0))
    _poly(cr, cx, cy, (0.0, 3.0), (5.6, 3.0))
    cr.stroke()


def draw_wrap_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _poly(cr, cx, cy, (-7.0, -4.5), (7.0, -4.5))
    _poly(cr, cx, cy, (-7.0, 4.5), (-1.0, 4.5))
    cr.stroke()
    cr.move_to(cx - 7.0, cy)
    cr.line_to(cx + 4.7, cy)
    cr.arc(cx + 4.7, cy + 2.25, 2.25, -math.pi / 2, math.pi / 2)
    cr.line_to(cx + 1.8, cy + 4.5)
    _poly(cr, cx, cy, (3.8, 2.5), (1.8, 4.5), (3.8, 6.5))
    cr.stroke()


def draw_format_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    """Pencil crossed with a brush."""
    _pen(cr, color)
    _poly(cr, cx, cy, (-7.0, 7.0), (-5.8, 3.4), (4.4, -6.8), (6.8, -4.4), (-3.4, 5.8), close=True)
    cr.stroke()
    _poly(cr, cx, cy, (-1.8, -3.6), (-4.6, -6.6), (-6.8, -4.4), (-3.8, -1.6))
    _poly(cr, cx, cy, (1.8, 3.8), (3.6, 5.6), (7.0, 7.0), (5.8, 3.4), (4.0, 1.6))
    cr.stroke()


def draw_open_external_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    rounded_rect(cr, cx - 6.0, cy - 6.5, 12.5, 11.0, 2.0)
    cr.stroke()
    _poly(cr, cx, cy, (-2.0, 1.5), (3.0, -3.5))
    _poly(cr, cx, cy, (-0.5, -3.5), (3.0, -3.5), (3.0, 0.0))
    cr.move_to(cx - 7.8, cy - 3.5)
    cr.line_to(cx - 7.8, cy + 4.0)
    cr.arc_negative(cx - 5.3, cy + 4.2, 2.5, math.pi, math.pi / 2)
    cr.line_to(cx + 4.0, cy + 6.7)
    cr.stroke()


def draw_window_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    """Window with one tab."""
    _pen(cr, color)
    rounded_rect(cr, cx - 6.5, cy - 6.5, 13.0, 13.0, 2.0)
    _poly(cr, cx, cy, (-1.5, -6.5), (-1.5, -3.5), (6.5, -3.5))
    cr.stroke()


def draw_status_bar_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    rounded_rect(cr, cx - 6.5, cy - 6.5, 13.0, 13.0, 2.0)
    _poly(cr, cx, cy, (-6.5, 3.5), (6.5, 3.5))
    cr.stroke()


def draw_globe_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    _pen(cr, color)
    _circle(cr, cx, cy, 7.0)
    _poly(cr, cx, cy, (-6.6, -2.5), (6.6, -2.5))
    _poly(cr, cx, cy, (-6.6, 2.5), (6.6, 2.5))
    cr.save()
    cr.translate(cx, cy)
    cr.scale(0.45, 1.0)
    _circle(cr, 0, 0, 7.0)
    cr.restore()
    cr.stroke()


def draw_formatted_view_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    """Two capital A of different sizes: the formatted Markdown view."""
    _pen(cr, color)
    _poly(cr, cx, cy, (-6.0, 4.5), (-3.6, -1.5), (-1.2, 4.5))
    _poly(cr, cx, cy, (-5.2, 2.5), (-2.0, 2.5))
    _poly(cr, cx, cy, (-1.2, 4.5), (2.4, -5.5), (6.0, 4.5))
    _poly(cr, cx, cy, (0.0, 1.5), (4.8, 1.5))
    cr.stroke()


def draw_syntax_view_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    """M and a down arrow: the Markdown source view."""
    _pen(cr, color)
    _poly(cr, cx, cy, (-6.5, 4.0), (-6.5, -4.0), (-3.5, 0.0), (-0.5, -4.0), (-0.5, 4.0))
    _poly(cr, cx, cy, (4.0, -4.0), (4.0, 4.0))
    _poly(cr, cx, cy, (1.8, 1.8), (4.0, 4.0), (6.2, 1.8))
    cr.stroke()
