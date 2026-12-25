"""Win11 Mica / Fluent color palettes, easing curves, and system theme detection."""
import subprocess
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    inv = 1.0 - t
    return 1.0 - inv * inv * inv


def ease_out_expo(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 if t >= 1.0 else 1.0 - pow(2.0, -10.0 * t)


def detect_system_dark() -> bool:
    """Detect whether Cinnamon / GTK desktop prefers dark mode."""
    try:
        out = subprocess.check_output(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            text=True, timeout=1.0
        ).strip().strip("'")
        if "dark" in out.lower():
            return True
        if "light" in out.lower():
            return False
    except Exception:
        pass
    try:
        out = subprocess.check_output(
            ["gsettings", "get", "org.cinnamon.desktop.interface", "gtk-theme"],
            text=True, timeout=1.0
        ).strip().strip("'")
        if "dark" in out.lower():
            return True
    except Exception:
        pass
    settings = Gtk.Settings.get_default()
    if settings and settings.get_property("gtk-application-prefer-dark-theme"):
        return True
    return True


DARK_PALETTE = {
    "is_dark": True,
    "win_bg": "#202020",
    "win_border": "#383838",
    "win_border_inactive": "#2c2c2c",
    "titlebar_bg": "#1c1c1c",
    "titlebar_inactive": "#202020",
    "tab_hover_bg": "rgba(255, 255, 255, 0.05)",
    "tab_divider": "rgba(255, 255, 255, 0.10)",
    "menubar_sep": "#1e1e1e",
    "editor_bg": "#272727",
    "editor_fg": "#ffffff",
    "editor_sel_bg": "#0078d4",
    "editor_sel_fg": "#ffffff",
    "editor_match_bg": "#6b4c00",
    "statusbar_sep": "#1d1d1d",
    "statusbar_div": "rgba(255, 255, 255, 0.12)",
    "text_primary": "#ffffff",
    "text_secondary": "#cfcfcf",
    "text_muted": "#9a9a9a",
    "text_disabled": "#6e6e6e",
    "btn_hover": "rgba(255, 255, 255, 0.0605)",
    "btn_pressed": "rgba(255, 255, 255, 0.0419)",
    "btn_checked": "rgba(255, 255, 255, 0.0605)",
    "close_hover": "#c42b1c",
    "close_pressed": "#a82417",
    "menu_bg": "#2c2c2c",
    "menu_border": "rgba(0, 0, 0, 0.35)",
    "menu_item_hover": "rgba(255, 255, 255, 0.0605)",
    "menu_sep": "rgba(255, 255, 255, 0.0837)",
    "card_bg": "#292929",
    "card_border": "#1d1d1d",
    "input_bg": "rgba(255, 255, 255, 0.0605)",
    "input_border": "rgba(255, 255, 255, 0.0698)",
    "accent": "#4cc2ff",
    "accent_hover": "#47b5ee",
    "accent_pressed": "#3ea2d6",
    "accent_fg": "#000000",
    "link": "#99ebff",
    "sec_btn_bg": "rgba(255, 255, 255, 0.0605)",
    "sec_btn_hover": "rgba(255, 255, 255, 0.0837)",
    "sec_btn_border": "rgba(255, 255, 255, 0.0698)",
    "dialog_top": "#2b2b2b",
    "dialog_footer": "#202020",
    "dialog_border": "#3c3c3c",
    "smoke": (0.0, 0.0, 0.0, 0.3),
    "scroll_thumb": "rgba(255, 255, 255, 0.5442)",
    "scroll_thumb_hover": "rgba(255, 255, 255, 0.5442)",
    "scroll_track": "rgba(44, 44, 44, 0.92)",
    "toggle_off_bg": "rgba(255, 255, 255, 0.05)",
    "toggle_off_border": "#9a9a9a",
    "toggle_knob_off": "#d0d0d0",
    "toggle_knob_on": "#000000",
    "shadow": "rgba(0, 0, 0, 0.45)",
    "layer_bg": "#282828",
    "layer_inactive": "#2b2b2b",
    "entry_sel_bg": "#0078d4",
    "menu_shortcut": "#c3c3c3",
    "card_body": "#252525",
    "flyout_bg": "#282828",
    "flyout_border": "#464646",
    "input_bg_focus": "#212121",
    "input_bottom": "#9d9d9d",
    "placeholder": "#cfcfcf",
    "grid_border": "#a2a2a2",
    "grid_bg": "#383838",
    "sec_btn_bottom": "rgba(255, 255, 255, 0.0698)",
    "accent_disabled": "rgba(255, 255, 255, 0.1581)",
    "accent_disabled_fg": "rgba(255, 255, 255, 0.53)",
    "accent_edge": "#42a7dc",
    "focus_ring": "#ffffff",
    "focus_inner": "#000000",
    "dialog_sep": "#1d1d1d",
}

LIGHT_PALETTE = {
    "is_dark": False,
    "win_bg": "#f3f3f3",
    "win_border": "#c5c5c5",
    "win_border_inactive": "#d8d8d8",
    "titlebar_bg": "#efefef",
    "titlebar_inactive": "#f3f3f3",
    "tab_hover_bg": "rgba(255, 255, 255, 0.45)",
    "tab_divider": "rgba(0, 0, 0, 0.10)",
    "menubar_sep": "#e5e5e5",
    "editor_bg": "#f9f9f9",
    "editor_fg": "#1a1a1a",
    "editor_sel_bg": "#97c6ea",
    "editor_sel_fg": "#000000",
    "editor_match_bg": "#ffe875",
    "statusbar_sep": "#e5e5e5",
    "statusbar_div": "rgba(0, 0, 0, 0.12)",
    "text_primary": "#1a1a1a",
    "text_secondary": "#5c5c5c",
    "text_muted": "#707070",
    "text_disabled": "#a0a0a0",
    "btn_hover": "rgba(0, 0, 0, 0.0373)",
    "btn_pressed": "rgba(0, 0, 0, 0.0241)",
    "btn_checked": "rgba(0, 0, 0, 0.0373)",
    "close_hover": "#c42b1c",
    "close_pressed": "#a82417",
    "menu_bg": "#fcfcfc",
    "menu_border": "rgba(0, 0, 0, 0.09)",
    "menu_item_hover": "rgba(0, 0, 0, 0.0373)",
    "menu_sep": "rgba(0, 0, 0, 0.0603)",
    "card_bg": "#fdfdfd",
    "card_border": "#e5e5e5",
    "input_bg": "rgba(255, 255, 255, 0.7)",
    "input_border": "rgba(0, 0, 0, 0.0578)",
    "accent": "#0067c0",
    "accent_hover": "#1975c5",
    "accent_pressed": "#0056a3",
    "accent_fg": "#ffffff",
    "link": "#003e92",
    "sec_btn_bg": "rgba(255, 255, 255, 0.7)",
    "sec_btn_hover": "rgba(249, 249, 249, 0.5)",
    "sec_btn_border": "rgba(0, 0, 0, 0.0578)",
    "dialog_top": "#ffffff",
    "dialog_footer": "#f3f3f3",
    "dialog_border": "#909090",
    "smoke": (0.0, 0.0, 0.0, 0.3),
    "scroll_thumb": "rgba(0, 0, 0, 0.4458)",
    "scroll_thumb_hover": "rgba(0, 0, 0, 0.4458)",
    "scroll_track": "rgba(249, 249, 249, 0.94)",
    "toggle_off_bg": "rgba(0, 0, 0, 0.03)",
    "toggle_off_border": "#686868",
    "toggle_knob_off": "#5c5c5c",
    "toggle_knob_on": "#ffffff",
    "shadow": "rgba(0, 0, 0, 0.18)",
    "layer_bg": "#f9f9f9",
    "layer_inactive": "#f9f9f9",
    "entry_sel_bg": "#0078d4",
    "menu_shortcut": "#5f5f5f",
    "card_body": "#f8f8f8",
    "flyout_bg": "#f9f9f9",
    "flyout_border": "#c3c3c3",
    "input_bg_focus": "#ffffff",
    "input_bottom": "#8a8a8a",
    "placeholder": "#5f5f5f",
    "grid_border": "#898989",
    "grid_bg": "#f2f2f2",
    "sec_btn_bottom": "rgba(0, 0, 0, 0.1622)",
    "accent_disabled": "rgba(0, 0, 0, 0.2169)",
    "accent_disabled_fg": "#ffffff",
    "accent_edge": "#003e73",
    "focus_ring": "#1a1a1a",
    "focus_inner": "#ffffff",
    "dialog_sep": "#e5e5e5",
}


def get_palette(theme_mode: str) -> dict:
    if theme_mode == "light":
        return LIGHT_PALETTE
    if theme_mode == "dark":
        return DARK_PALETTE
    return DARK_PALETTE if detect_system_dark() else LIGHT_PALETTE


def parse_rgba(color_str: str):
    """Parse '#rrggbb' or 'rgba(r,g,b,a)' into (r, g, b, a) floats 0..1."""
    s = color_str.strip()
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 6:
            return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, 1.0)
        if len(h) == 8:
            return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, int(h[6:8], 16) / 255.0)
    if s.startswith("rgba("):
        parts = [float(x.strip()) for x in s[5:-1].split(",")]
        return (parts[0] / 255.0, parts[1] / 255.0, parts[2] / 255.0, parts[3])
    rgba = Gdk.RGBA()
    rgba.parse(s)
    return (rgba.red, rgba.green, rgba.blue, rgba.alpha)


def set_cairo_color(cr, color_str: str, alpha_mul: float = 1.0):
    r, g, b, a = parse_rgba(color_str)
    cr.set_source_rgba(r, g, b, a * alpha_mul)


def rounded_rect(cr, x: float, y: float, w: float, h: float, r: float):
    import math
    r = min(r, w / 2.0, h / 2.0)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def top_rounded_rect(cr, x: float, y: float, w: float, h: float, r: float):
    import math
    r = min(r, w / 2.0, h)
    cr.new_sub_path()
    cr.move_to(x, y + h)
    cr.line_to(x, y + r)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.line_to(x + w - r, y)
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.line_to(x + w, y + h)
    cr.close_path()


def soft_shadow(cr, x: float, y: float, w: float, h: float, r: float, dark: bool, size: int = 16, alpha: float = 1.0):
    """Blurred drop shadow around a rounded box; it needs size pixels of room, size + 4 below."""
    peak = (0.32 if dark else 0.12) * alpha
    for i in range(size, 0, -1):
        cr.set_source_rgba(0, 0, 0, peak * 2.0 * (size - i + 1) / (size * (size + 1)))
        rounded_rect(cr, x - i * 0.5, y - i * 0.1 + 1, w + i, h + i * 1.1, r + i * 0.5)
        cr.fill()


def build_css(p: dict) -> bytes:
    """Build GTK3 CSS for editor textview, inputs, and helper widgets."""
    import os
    arrow = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "chevron-down-symbolic.svg")
    font = '"Segoe UI Variable", "Segoe UI", sans-serif'
    css = f"""
    .np-root {{
        background-color: transparent;
        color: {p['text_primary']};
        font-family: {font};
    }}
    textview.np-editor, textview.np-editor text {{
        background-color: {p['editor_bg']};
        background-image: none;
        color: {p['editor_fg']};
        caret-color: {p['text_primary']};
    }}
    textview.np-editor text selection {{
        background-color: {p['editor_sel_bg']};
        background-image: none;
        color: {p['editor_sel_fg']};
    }}
    .np-entry {{
        background-color: {p['input_bg']};
        background-image: none;
        color: {p['text_primary']};
        border: 1px solid {p['input_border']};
        border-image: none;
        border-bottom: 1px solid {p['input_bottom']};
        border-radius: 4px;
        box-shadow: none;
        outline-style: none;
        padding: 0 10px;
        min-height: 30px;
        font-family: {font};
        font-size: 14px;
        caret-color: {p['text_primary']};
    }}
    .np-entry:focus {{
        background-color: {p['input_bg_focus']};
        border-bottom: 2px solid {p['accent']};
        box-shadow: none;
        min-height: 29px;
    }}
    .np-entry selection {{
        background-color: {p['entry_sel_bg']};
        color: #ffffff;
    }}
    .np-btn-sec, .np-btn-accent {{
        border-radius: 4px;
        border-image: none;
        padding: 0 11px;
        min-height: 30px;
        min-width: 16px;
        font-family: {font};
        font-size: 14px;
        font-weight: 400;
        box-shadow: none;
        text-shadow: none;
        -gtk-icon-shadow: none;
        outline-style: none;
        background-image: none;
    }}
    .np-btn-sec {{
        background-color: {p['sec_btn_bg']};
        color: {p['text_primary']};
        border: 1px solid {p['sec_btn_border']};
        border-bottom-color: {p['sec_btn_bottom']};
    }}
    .np-btn-sec:hover {{ background-color: {p['sec_btn_hover']}; }}
    .np-btn-sec:disabled {{ color: {p['text_disabled']}; }}
    .np-btn-accent {{
        background-color: {p['accent']};
        color: {p['accent_fg']};
        border: 1px solid {p['accent']};
        border-bottom-color: {p['accent_edge']};
    }}
    .np-btn-accent:hover {{ background-color: {p['accent_hover']}; }}
    .np-btn-accent:disabled {{
        background-color: {p['accent_disabled']};
        color: {p['accent_disabled_fg']};
        border-color: transparent;
    }}
    .np-btn-sec:focus, .np-btn-accent:focus {{
        border-color: {p['focus_inner']};
        box-shadow: 0 0 0 2px {p['focus_ring']};
    }}
    .np-btn-sec label, .np-btn-accent label {{ color: inherit; text-shadow: none; }}
    .np-settings-scroll, .np-settings-scroll viewport {{
        background-color: transparent;
        background-image: none;
    }}
    .np-settings-scroll combobox button.combo {{
        background-color: {p['sec_btn_bg']};
        background-image: none;
        color: {p['text_primary']};
        border: 1px solid {p['sec_btn_border']};
        border-image: none;
        border-bottom-color: {p['sec_btn_bottom']};
        border-radius: 4px;
        padding: 0 8px 0 11px;
        min-height: 30px;
        box-shadow: none;
        text-shadow: none;
        outline-style: none;
        font-family: {font};
        font-size: 14px;
    }}
    .np-settings-scroll combobox button.combo:hover {{ background-color: {p['sec_btn_hover']}; }}
    .np-settings-scroll combobox button.combo cellview {{ color: {p['text_primary']}; }}
    .np-settings-scroll combobox arrow {{
        -gtk-icon-source: -gtk-recolor(url("file://{arrow}"));
        color: {p['text_secondary']};
        -gtk-icon-transform: none;
        min-width: 16px;
        min-height: 16px;
        margin: 7px 0;   /* the arrow is stretched to its box, so keep it square */
        padding: 0;
    }}
    tooltip, tooltip.background {{
        background-color: {p['menu_bg']};
        background-image: none;
        border: 1px solid {p['menu_border']};
        border-radius: 4px;
        box-shadow: none;
        padding: 0;
    }}
    tooltip decoration {{ background-color: transparent; box-shadow: none; border: none; }}
    tooltip label {{
        color: {p['text_primary']};
        text-shadow: none;
        font-family: {font};
        font-size: 12px;
        padding: 3px 4px;
    }}
    """
    return css.encode("utf-8")
