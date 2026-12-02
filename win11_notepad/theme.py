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
    "titlebar_inactive": "#181818",
    "tab_active_bg": "#282828",
    "tab_hover_bg": "rgba(255, 255, 255, 0.055)",
    "tab_divider": "rgba(255, 255, 255, 0.10)",
    "menubar_bg": "#282828",
    "menubar_sep": "#1e1e1e",
    "editor_bg": "#272727",
    "editor_fg": "#ffffff",
    "editor_sel_bg": "#0078d4",
    "editor_sel_fg": "#ffffff",
    "editor_match_bg": "#6b4c00",
    "editor_match_active_bg": "#b07b00",
    "statusbar_bg": "#222222",
    "statusbar_sep": "#1d1d1d",
    "statusbar_div": "rgba(255, 255, 255, 0.12)",
    "text_primary": "#ffffff",
    "text_secondary": "#cfcfcf",
    "text_muted": "#9a9a9a",
    "text_disabled": "#6e6e6e",
    "btn_hover": "rgba(255, 255, 255, 0.075)",
    "btn_pressed": "rgba(255, 255, 255, 0.045)",
    "btn_checked": "rgba(255, 255, 255, 0.11)",
    "close_hover": "#c42b1c",
    "close_pressed": "#a82417",
    "menu_bg": "#2c2c2c",
    "menu_border": "#3c3c3c",
    "menu_item_hover": "rgba(255, 255, 255, 0.075)",
    "menu_sep": "rgba(255, 255, 255, 0.085)",
    "card_bg": "#2b2b2b",
    "card_bg_alt": "#323232",
    "card_border": "#3b3b3b",
    "input_bg": "#212121",
    "input_border": "#484848",
    "accent": "#4cc2ff",
    "accent_hover": "#47b5ee",
    "accent_pressed": "#3ea2d6",
    "accent_fg": "#000000",
    "link": "#60cdff",
    "sec_btn_bg": "#373737",
    "sec_btn_hover": "#414141",
    "sec_btn_border": "#474747",
    "dialog_top": "#2b2b2b",
    "dialog_footer": "#202020",
    "dialog_border": "#424242",
    "smoke": (0.0, 0.0, 0.0, 0.48),
    "scroll_thumb": "rgba(255, 255, 255, 0.42)",
    "scroll_thumb_hover": "rgba(255, 255, 255, 0.62)",
    "scroll_track": "rgba(44, 44, 44, 0.92)",
    "toggle_off_bg": "rgba(255, 255, 255, 0.05)",
    "toggle_off_border": "#9a9a9a",
    "toggle_knob_off": "#d0d0d0",
    "toggle_knob_on": "#000000",
    "shadow": "rgba(0, 0, 0, 0.45)",
}

LIGHT_PALETTE = {
    "is_dark": False,
    "win_bg": "#f3f3f3",
    "win_border": "#c5c5c5",
    "win_border_inactive": "#d8d8d8",
    "titlebar_bg": "#efefef",
    "titlebar_inactive": "#f4f4f4",
    "tab_active_bg": "#f9f9f9",
    "tab_hover_bg": "rgba(0, 0, 0, 0.045)",
    "tab_divider": "rgba(0, 0, 0, 0.10)",
    "menubar_bg": "#f9f9f9",
    "menubar_sep": "#e5e5e5",
    "editor_bg": "#f9f9f9",
    "editor_fg": "#1a1a1a",
    "editor_sel_bg": "#0078d4",
    "editor_sel_fg": "#ffffff",
    "editor_match_bg": "#ffe875",
    "editor_match_active_bg": "#ffaa00",
    "statusbar_bg": "#f3f3f3",
    "statusbar_sep": "#e5e5e5",
    "statusbar_div": "rgba(0, 0, 0, 0.12)",
    "text_primary": "#1a1a1a",
    "text_secondary": "#5c5c5c",
    "text_muted": "#707070",
    "text_disabled": "#a0a0a0",
    "btn_hover": "rgba(0, 0, 0, 0.05)",
    "btn_pressed": "rgba(0, 0, 0, 0.03)",
    "btn_checked": "rgba(0, 0, 0, 0.075)",
    "close_hover": "#c42b1c",
    "close_pressed": "#a82417",
    "menu_bg": "#fbfcfc",
    "menu_border": "#dcdcdc",
    "menu_item_hover": "rgba(0, 0, 0, 0.045)",
    "menu_sep": "rgba(0, 0, 0, 0.08)",
    "card_bg": "#ffffff",
    "card_bg_alt": "#f7f7f7",
    "card_border": "#e3e3e3",
    "input_bg": "#ffffff",
    "input_border": "#d1d1d1",
    "accent": "#0067c0",
    "accent_hover": "#1975c5",
    "accent_pressed": "#0056a3",
    "accent_fg": "#ffffff",
    "link": "#005fb8",
    "sec_btn_bg": "#fbfbfb",
    "sec_btn_hover": "#f4f4f4",
    "sec_btn_border": "#dcdcdc",
    "dialog_top": "#ffffff",
    "dialog_footer": "#f3f3f3",
    "dialog_border": "#d6d6d6",
    "smoke": (0.0, 0.0, 0.0, 0.30),
    "scroll_thumb": "rgba(0, 0, 0, 0.38)",
    "scroll_thumb_hover": "rgba(0, 0, 0, 0.56)",
    "scroll_track": "rgba(249, 249, 249, 0.94)",
    "toggle_off_bg": "rgba(0, 0, 0, 0.03)",
    "toggle_off_border": "#686868",
    "toggle_knob_off": "#5c5c5c",
    "toggle_knob_on": "#ffffff",
    "shadow": "rgba(0, 0, 0, 0.18)",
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


def build_css(p: dict) -> bytes:
    """Build GTK3 CSS for editor textview, inputs, and helper widgets."""
    css = f"""
    .np-root {{
        background-color: transparent;
        color: {p['text_primary']};
        font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
    }}
    textview.np-editor, textview.np-editor text {{
        background-color: {p['editor_bg']};
        color: {p['editor_fg']};
        caret-color: {p['text_primary']};
    }}
    textview.np-editor text selection {{
        background-color: {p['editor_sel_bg']};
        color: {p['editor_sel_fg']};
    }}
    .np-find-card {{
        background-color: {p['card_bg']};
        border: 1px solid {p['card_border']};
        border-radius: 8px;
        box-shadow: 0 4px 16px {p['shadow']};
    }}
    .np-entry {{
        background-color: {p['input_bg']};
        color: {p['text_primary']};
        border: 1px solid {p['input_border']};
        border-bottom: 1px solid {p['text_muted']};
        border-radius: 4px;
        padding: 4px 8px;
        min-height: 24px;
        font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
        font-size: 13px;
        caret-color: {p['text_primary']};
    }}
    .np-entry:focus {{
        border-bottom: 2px solid {p['accent']};
        padding-bottom: 3px;
    }}
    .np-entry selection {{
        background-color: {p['editor_sel_bg']};
        color: {p['editor_sel_fg']};
    }}
    .np-btn-sec {{
        background-color: {p['sec_btn_bg']};
        color: {p['text_primary']};
        border: 1px solid {p['sec_btn_border']};
        border-radius: 4px;
        padding: 4px 12px;
        font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
        font-size: 13px;
        box-shadow: none;
        background-image: none;
    }}
    .np-btn-sec:hover {{
        background-color: {p['sec_btn_hover']};
    }}
    .np-btn-sec:disabled {{
        color: {p['text_disabled']};
        opacity: 0.65;
    }}
    .np-btn-accent {{
        background-color: {p['accent']};
        color: {p['accent_fg']};
        border: 1px solid transparent;
        border-radius: 4px;
        padding: 5px 14px;
        font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
        font-size: 13px;
        font-weight: 600;
        box-shadow: none;
        background-image: none;
    }}
    .np-btn-accent:hover {{
        background-color: {p['accent_hover']};
    }}
    .np-btn-accent:focus {{
        outline-color: {p['text_primary']};
        outline-style: solid;
        outline-width: 1px;
        outline-offset: 1px;
    }}
    .np-btn-accent:disabled {{
        opacity: 0.45;
    }}
    .np-settings-scroll, .np-settings-scroll viewport {{
        background-color: transparent;
    }}
    combobox button.combo {{
        background-color: {p['sec_btn_bg']};
        color: {p['text_primary']};
        border: 1px solid {p['sec_btn_border']};
        border-radius: 4px;
        padding: 4px 10px;
        background-image: none;
        box-shadow: none;
        font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
        font-size: 13px;
    }}
    combobox button.combo:hover {{
        background-color: {p['sec_btn_hover']};
    }}
    """
    return css.encode("utf-8")
