"""Clean-room vector icons (Cairo) matching Windows 11 Notepad geometry & SVG assets."""
import math
import os
import re
import xml.etree.ElementTree as ET
import cairo
from .theme import set_cairo_color, rounded_rect

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
_GEAR_CACHE = None


def _svg_arc_to_cairo(cr: cairo.Context, x1: float, y1: float, rx: float, ry: float,
                       phi_deg: float, large_arc: int, sweep: int, x2: float, y2: float):
    """Convert SVG elliptical arc command to Cairo arc/transform."""
    if (x1 == x2 and y1 == y2) or rx == 0 or ry == 0:
        cr.line_to(x2, y2)
        return
    rx, ry = abs(rx), abs(ry)
    phi = math.radians(phi_deg)
    cp, sp = math.cos(phi), math.sin(phi)
    dx2 = (x1 - x2) / 2.0
    dy2 = (y1 - y2) / 2.0
    x1p = cp * dx2 + sp * dy2
    y1p = -sp * dx2 + cp * dy2
    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
    if lam > 1.0:
        s = math.sqrt(lam)
        rx *= s
        ry *= s
    num = max(0.0, rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p)
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    coef = math.sqrt(num / den) if den > 1e-12 else 0.0
    if large_arc == sweep:
        coef = -coef
    cxp = coef * (rx * y1p) / ry
    cyp = coef * -(ry * x1p) / rx
    cx = cp * cxp - sp * cyp + (x1 + x2) / 2.0
    cy = sp * cxp + cp * cyp + (y1 + y2) / 2.0

    def vec_ang(ux, uy, vx, vy):
        dot = ux * vx + uy * vy
        mag = math.hypot(ux, uy) * math.hypot(vx, vy)
        c = max(-1.0, min(1.0, dot / mag)) if mag > 1e-12 else 1.0
        ang = math.acos(c)
        return -ang if (ux * vy - uy * vx) < 0 else ang

    t1 = vec_ang(1.0, 0.0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = vec_ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dt > 0:
        dt -= 2.0 * math.pi
    elif sweep and dt < 0:
        dt += 2.0 * math.pi

    cr.save()
    cr.translate(cx, cy)
    cr.rotate(phi)
    cr.scale(rx, ry)
    if sweep:
        cr.arc(0.0, 0.0, 1.0, t1, t1 + dt)
    else:
        cr.arc_negative(0.0, 0.0, 1.0, t1, t1 + dt)
    cr.restore()


def _load_gear_svg():
    global _GEAR_CACHE
    if _GEAR_CACHE is not None:
        return _GEAR_CACHE
    svg_path = os.path.join(ASSETS_DIR, "icone-engrenagem-monocromatico.svg")
    tree = ET.parse(svg_path)
    root = tree.getroot()
    vb = [float(v) for v in root.attrib.get("viewBox", "0 0 64 64").split()]
    paths = []
    circles = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "path" and "d" in elem.attrib:
            tokens = re.findall(r"[MLAZmlaz]|[-+]?\d*\.?\d+", elem.attrib["d"])
            paths.append(tokens)
        elif tag == "circle":
            circles.append((
                float(elem.attrib.get("cx", 0)),
                float(elem.attrib.get("cy", 0)),
                float(elem.attrib.get("r", 0)),
            ))
    _GEAR_CACHE = (vb[2], vb[3], paths, circles)
    return _GEAR_CACHE


def draw_notepad_app_icon(cr: cairo.Context, x: float, y: float, size: float):
    """Draw the Windows 11 spiral-bound blue Notepad icon matching 1920x1080 title/taskbar reference."""
    cr.save()
    cr.new_path()
    s = size / 16.0
    cr.translate(x, y)
    cr.scale(s, s)

    # Warm brown back cover (clean rounded bottom corners matching taskbar reference)
    cr.set_source_rgb(0.65, 0.33, 0.03)
    rounded_rect(cr, 1.8, 12.2, 12.4, 3.2, 1.1)
    cr.fill()
    cr.set_source_rgba(0.28, 0.12, 0.01, 0.45)
    rounded_rect(cr, 1.8, 12.2, 12.4, 1.6, 0.5)
    cr.fill()

    # Off-white stacked paper edge
    cr.set_source_rgb(0.91, 0.90, 0.89)
    rounded_rect(cr, 1.8, 11.4, 12.4, 2.5, 0.9)
    cr.fill()
    cr.set_source_rgba(0.65, 0.63, 0.60, 0.45)
    cr.rectangle(1.8, 13.1, 12.4, 0.6)
    cr.fill()

    # Sky-blue rounded page body
    pat = cairo.LinearGradient(2.0, 2.0, 14.0, 13.0)
    pat.add_color_stop_rgb(0.0, 0.44, 0.84, 0.97)
    pat.add_color_stop_rgb(1.0, 0.28, 0.71, 0.89)
    cr.set_source(pat)
    rounded_rect(cr, 1.8, 2.0, 12.4, 11.0, 1.1)
    cr.fill()

    # Top binding loops (4 symmetrical dark-teal loops)
    ring_xs = [3.1, 5.85, 8.65, 11.4]
    for rx in ring_xs:
        cr.set_source_rgb(0.02, 0.40, 0.57)
        rounded_rect(cr, rx, 0.7, 1.5, 2.4, 0.5)
        cr.fill()
        cr.set_source_rgba(0.38, 0.82, 0.96, 0.28)
        cr.rectangle(rx, 2.0, 1.5, 0.95)
        cr.fill()

    # Three horizontal rounded lines
    cr.set_source_rgb(0.03, 0.42, 0.59)
    for ly in (4.8, 7.1, 9.4):
        rounded_rect(cr, 3.8, ly, 8.4, 1.2, 0.45)
        cr.fill()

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
    cr.set_line_width(1.1)
    cr.move_to(cx - 5.0, cy + 0.5)
    cr.line_to(cx + 5.0, cy + 0.5)
    cr.stroke()


def draw_maximize_glyph(cr: cairo.Context, cx: float, cy: float, maximized: bool, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.1)
    if not maximized:
        rounded_rect(cr, cx - 4.5, cy - 4.5, 9.0, 9.0, 1.0)
        cr.stroke()
    else:
        # Restore stacked squares
        rounded_rect(cr, cx - 4.5, cy - 2.5, 7.0, 7.0, 0.8)
        cr.stroke()
        cr.move_to(cx - 2.2, cy - 2.8)
        cr.line_to(cx - 2.2, cy - 4.5)
        cr.line_to(cx + 4.5, cy - 4.5)
        cr.line_to(cx + 4.5, cy + 2.2)
        cr.line_to(cx + 2.8, cy + 2.2)
        cr.stroke()


def draw_plus_glyph(cr: cairo.Context, cx: float, cy: float, r: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.25)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.move_to(cx - r, cy)
    cr.line_to(cx + r, cy)
    cr.move_to(cx, cy - r)
    cr.line_to(cx, cy + r)
    cr.stroke()


def draw_chevron(cr: cairo.Context, cx: float, cy: float, direction: str, size: float, color: str, lw: float = 1.2):
    """direction: 'down', 'up', 'left', 'right'"""
    set_cairo_color(cr, color)
    cr.set_line_width(lw)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    h = size * 0.55
    if direction == "down":
        cr.move_to(cx - size, cy - h * 0.5)
        cr.line_to(cx, cy + h * 0.7)
        cr.line_to(cx + size, cy - h * 0.5)
    elif direction == "up":
        cr.move_to(cx - size, cy + h * 0.5)
        cr.line_to(cx, cy - h * 0.7)
        cr.line_to(cx + size, cy + h * 0.5)
    elif direction == "right":
        cr.move_to(cx - h * 0.5, cy - size)
        cr.line_to(cx + h * 0.7, cy)
        cr.line_to(cx - h * 0.5, cy + size)
    elif direction == "left":
        cr.move_to(cx + h * 0.5, cy - size)
        cr.line_to(cx - h * 0.7, cy)
        cr.line_to(cx + h * 0.5, cy + size)
    cr.stroke()


def draw_back_arrow(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.3)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.move_to(cx + 5.5, cy)
    cr.line_to(cx - 5.5, cy)
    cr.move_to(cx - 1.0, cy - 4.5)
    cr.line_to(cx - 5.5, cy)
    cr.line_to(cx - 1.0, cy + 4.5)
    cr.stroke()


def draw_gear_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    """Render Settings gear icon directly from assets/icone-engrenagem-monocromatico.svg."""
    vw, vh, paths, circles = _load_gear_svg()
    cr.save()
    cr.new_path()
    target = 23.0  # 64x64 viewBox -> ~14px visual diameter at 100% DPI
    scale = target / vw
    cr.translate(cx - target / 2.0, cy - (target * vh / vw) / 2.0)
    cr.scale(scale, scale)
    set_cairo_color(cr, color)
    cr.set_line_width(2.6)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)

    for tokens in paths:
        i = 0
        cmd = None
        cur_x, cur_y = 0.0, 0.0
        while i < len(tokens):
            tok = tokens[i]
            if tok.isalpha():
                cmd = tok
                i += 1
                if cmd in ("Z", "z"):
                    cr.close_path()
                continue
            if cmd == "M":
                cur_x, cur_y = float(tokens[i]), float(tokens[i + 1])
                cr.move_to(cur_x, cur_y)
                i += 2
                cmd = "L"
            elif cmd == "L":
                cur_x, cur_y = float(tokens[i]), float(tokens[i + 1])
                cr.line_to(cur_x, cur_y)
                i += 2
            elif cmd == "A":
                rx, ry = float(tokens[i]), float(tokens[i + 1])
                rot = float(tokens[i + 2])
                large, sweep = int(float(tokens[i + 3])), int(float(tokens[i + 4]))
                nx, ny = float(tokens[i + 5]), float(tokens[i + 6])
                _svg_arc_to_cairo(cr, cur_x, cur_y, rx, ry, rot, large, sweep, nx, ny)
                cur_x, cur_y = nx, ny
                i += 7
            else:
                i += 1
        cr.stroke()

    for ccx, ccy, ccr in circles:
        cr.new_sub_path()
        cr.arc(ccx, ccy, ccr, 0, 2 * math.pi)
        cr.stroke()

    cr.restore()


def draw_search_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    cr.save()
    cr.new_path()
    set_cairo_color(cr, color)
    cr.set_line_width(1.25)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.new_sub_path()
    cr.arc(cx - 1.2, cy - 1.2, 4.2, 0, 2 * math.pi)
    cr.stroke()
    cr.move_to(cx + 1.8, cy + 1.8)
    cr.line_to(cx + 5.2, cy + 5.2)
    cr.stroke()
    cr.restore()


def draw_sliders_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    cr.save()
    cr.new_path()
    set_cairo_color(cr, color)
    cr.set_line_width(1.2)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    # Top line + knob left
    cr.move_to(cx - 6, cy - 3); cr.line_to(cx - 3, cy - 3)
    cr.move_to(cx + 0.5, cy - 3); cr.line_to(cx + 6, cy - 3)
    cr.stroke()
    cr.new_sub_path()
    cr.arc(cx - 1.2, cy - 3, 1.7, 0, 2 * math.pi); cr.stroke()
    # Bottom line + knob right
    cr.move_to(cx - 6, cy + 3); cr.line_to(cx + 0.5, cy + 3)
    cr.move_to(cx + 4, cy + 3); cr.line_to(cx + 6, cy + 3)
    cr.stroke()
    cr.new_sub_path()
    cr.arc(cx + 2.2, cy + 3, 1.7, 0, 2 * math.pi); cr.stroke()
    cr.restore()


def draw_bullet_list_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    cr.save()
    cr.new_path()
    set_cairo_color(cr, color)
    cr.set_line_width(1.25)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for dy in (-4.0, 0.0, 4.0):
        cr.new_sub_path()
        cr.arc(cx - 5.0, cy + dy, 0.9, 0, 2 * math.pi)
        cr.fill()
        cr.move_to(cx - 2.0, cy + dy)
        cr.line_to(cx + 6.0, cy + dy)
        cr.stroke()
    cr.restore()


def draw_link_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.25)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    rounded_rect(cr, cx - 6.5, cy - 2.8, 6.0, 5.6, 2.5)
    cr.stroke()
    rounded_rect(cr, cx + 0.5, cy - 2.8, 6.0, 5.6, 2.5)
    cr.stroke()
    cr.move_to(cx - 2.2, cy)
    cr.line_to(cx + 2.2, cy)
    cr.stroke()


def draw_table_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.15)
    rounded_rect(cr, cx - 5.5, cy - 4.8, 11.0, 9.6, 1.2)
    cr.stroke()
    cr.move_to(cx - 5.5, cy - 1.5); cr.line_to(cx + 5.5, cy - 1.5)
    cr.move_to(cx - 5.5, cy + 1.8); cr.line_to(cx + 5.5, cy + 1.8)
    cr.move_to(cx - 0.5, cy - 4.8); cr.line_to(cx - 0.5, cy + 4.8)
    cr.stroke()


def draw_clear_format_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.2)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    # Small 'A' top-left
    cr.move_to(cx - 5.8, cy + 2.5); cr.line_to(cx - 3.3, cy - 4.5); cr.line_to(cx - 0.8, cy + 2.5)
    cr.move_to(cx - 4.9, cy + 0.3); cr.line_to(cx - 1.7, cy + 0.3)
    cr.stroke()
    # Eraser bottom-right
    cr.save()
    cr.translate(cx + 2.5, cy + 2.2)
    cr.rotate(-math.pi / 4.0)
    rounded_rect(cr, -3.2, -1.8, 6.4, 3.6, 0.7)
    cr.stroke()
    cr.restore()


def draw_writing_tools_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.2)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    # Pen diagonal
    cr.move_to(cx - 4.5, cy + 4.5)
    cr.line_to(cx - 3.2, cy + 1.5)
    cr.line_to(cx + 2.5, cy - 4.2)
    cr.line_to(cx + 4.5, cy - 2.2)
    cr.line_to(cx - 1.2, cy + 3.5)
    cr.close_path()
    cr.stroke()
    # Small sparkle
    cr.move_to(cx - 4.5, cy - 4.2); cr.line_to(cx - 4.5, cy - 1.8)
    cr.move_to(cx - 5.7, cy - 3.0); cr.line_to(cx - 3.3, cy - 3.0)
    cr.stroke()


def draw_megaphone_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.2)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.move_to(cx - 5.0, cy - 1.5)
    cr.line_to(cx - 2.0, cy - 1.5)
    cr.line_to(cx + 4.0, cy - 4.8)
    cr.line_to(cx + 4.0, cy + 4.2)
    cr.line_to(cx - 2.0, cy + 1.2)
    cr.line_to(cx - 5.0, cy + 1.2)
    cr.close_path()
    cr.stroke()
    cr.move_to(cx - 2.5, cy + 1.4)
    cr.line_to(cx - 1.5, cy + 4.8)
    cr.stroke()


def draw_checkmark_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.4)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.move_to(cx - 4.2, cy + 0.2)
    cr.line_to(cx - 1.2, cy + 3.2)
    cr.line_to(cx + 4.5, cy - 3.2)
    cr.stroke()


def draw_trash_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.2)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.move_to(cx - 5.0, cy - 3.5); cr.line_to(cx + 5.0, cy - 3.5)
    cr.move_to(cx - 2.0, cy - 3.5); cr.line_to(cx - 2.0, cy - 5.2); cr.line_to(cx + 2.0, cy - 5.2); cr.line_to(cx + 2.0, cy - 3.5)
    cr.stroke()
    rounded_rect(cr, cx - 3.8, cy - 3.5, 7.6, 8.8, 1.0)
    cr.stroke()
    cr.move_to(cx - 1.4, cy - 1.2); cr.line_to(cx - 1.4, cy + 3.2)
    cr.move_to(cx + 1.4, cy - 1.2); cr.line_to(cx + 1.4, cy + 3.2)
    cr.stroke()


def draw_scissors_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    cr.save()
    cr.new_path()
    set_cairo_color(cr, color)
    cr.set_line_width(1.15)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.new_sub_path(); cr.arc(cx - 3.2, cy + 3.2, 2.0, 0, 2 * math.pi); cr.stroke()
    cr.new_sub_path(); cr.arc(cx + 3.2, cy + 3.2, 2.0, 0, 2 * math.pi); cr.stroke()
    cr.move_to(cx - 2.0, cy + 1.6); cr.line_to(cx + 3.2, cy - 4.8)
    cr.move_to(cx + 2.0, cy + 1.6); cr.line_to(cx - 3.2, cy - 4.8)
    cr.stroke()
    cr.restore()


def draw_copy_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.15)
    rounded_rect(cr, cx - 2.0, cy - 5.0, 6.8, 8.2, 1.0)
    cr.stroke()
    cr.move_to(cx - 2.2, cy - 2.8)
    cr.line_to(cx - 4.8, cy - 2.8)
    cr.line_to(cx - 4.8, cy + 5.2)
    cr.line_to(cx + 2.0, cy + 5.2)
    cr.line_to(cx + 2.0, cy + 3.2)
    cr.stroke()


def draw_paste_glyph(cr: cairo.Context, cx: float, cy: float, color: str):
    set_cairo_color(cr, color)
    cr.set_line_width(1.15)
    rounded_rect(cr, cx - 4.5, cy - 3.8, 9.0, 9.2, 1.1)
    cr.stroke()
    rounded_rect(cr, cx - 2.0, cy - 5.2, 4.0, 2.4, 0.8)
    cr.stroke()
