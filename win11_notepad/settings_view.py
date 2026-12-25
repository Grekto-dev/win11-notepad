"""In-window Windows 11 Settings Page with animated expanders, toggles, checkbox, language & font preview."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo
from .theme import ease_out_cubic, set_cairo_color, rounded_rect
from .i18n import LANGUAGES, tr
from . import icons


FONT = "Segoe UI Variable"


class Win11Toggle(Gtk.Box):
    """40x20 animated Win11 toggle switch with On/Off (Ativado/Desativado) label."""

    def __init__(self, initial: bool, get_palette_fn, get_lang_fn, on_change):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.state = initial
        self.get_palette = get_palette_fn
        self.get_lang = get_lang_fn
        self.on_change = on_change
        self._anim_t = 1.0 if initial else 0.0
        self._anim_id = 0
        self._hover = False

        self.lbl = Gtk.Label(xalign=0.0)
        self.lbl.set_size_request(68, -1)
        self._update_label()

        self.sw = Gtk.DrawingArea()
        self.sw.set_size_request(40, 20)
        self.sw.set_valign(Gtk.Align.CENTER)
        self.sw.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        self.sw.connect("draw", self._on_draw)
        self.sw.connect("enter-notify-event", lambda *_: self._set_hov(True))
        self.sw.connect("leave-notify-event", lambda *_: self._set_hov(False))
        self.sw.connect("button-press-event", self._on_click)
        self.pack_start(self.sw, False, False, 0)
        self.pack_start(self.lbl, False, False, 0)

    def _set_hov(self, v):
        self._hover = v
        self.sw.queue_draw()
        return False

    def _update_label(self):
        p = self.get_palette()
        lang = self.get_lang()
        txt = tr(lang, "on" if self.state else "off")
        self.lbl.set_markup(f"<span font_desc='{FONT} 14px' foreground='{p['text_primary']}'>{txt}</span>")

    def refresh_palette(self):
        self._update_label()
        self.sw.queue_draw()

    def _on_click(self, *_):
        self.state = not self.state
        self._update_label()
        self._start_anim()
        self.on_change(self.state)
        return True

    def _start_anim(self):
        if self._anim_id:
            GLib.source_remove(self._anim_id)
        start_t = self._anim_t
        target_t = 1.0 if self.state else 0.0
        start_ms = GLib.get_monotonic_time() // 1000

        def _tick():
            now = GLib.get_monotonic_time() // 1000
            p = min(1.0, (now - start_ms) / 120.0)
            self._anim_t = start_t + (target_t - start_t) * ease_out_cubic(p)
            self.sw.queue_draw()
            if p >= 1.0:
                self._anim_id = 0
                return False
            return True

        self._anim_id = GLib.timeout_add(16, _tick)

    def _on_draw(self, w, cr):
        p = self.get_palette()
        t = self._anim_t
        if t > 0.5:
            set_cairo_color(cr, p["accent_hover"] if self._hover else p["accent"])
            rounded_rect(cr, 0, 0, 40, 20, 10.0)
            cr.fill()
        else:
            set_cairo_color(cr, p["toggle_off_bg"])
            rounded_rect(cr, 0.5, 0.5, 39, 19, 9.5)
            cr.fill_preserve()
            set_cairo_color(cr, p["toggle_off_border"])
            cr.set_line_width(1.0)
            cr.stroke()

        kx = 10.0 + t * 20.0
        kr = 6.5 if self._hover else 6.0
        set_cairo_color(cr, p["toggle_knob_on"] if t > 0.5 else p["toggle_knob_off"])
        cr.new_sub_path()
        cr.arc(kx, 10.0, kr, 0, 6.28318)
        cr.fill()
        return False


class Win11CheckBox(Gtk.EventBox):
    """Fluent 20x20 rounded checkbox with label."""

    def __init__(self, initial: bool, label_key: str, get_palette_fn, get_lang_fn, on_change):
        super().__init__()
        self.checked = initial
        self.label_key = label_key
        self.get_palette = get_palette_fn
        self.get_lang = get_lang_fn
        self.on_change = on_change
        self._hover = False

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.add(box)

        self.da = Gtk.DrawingArea()
        self.da.set_size_request(20, 20)
        self.da.set_valign(Gtk.Align.CENTER)
        self.da.connect("draw", self._on_draw)
        box.pack_start(self.da, False, False, 0)

        self.lbl = Gtk.Label(xalign=0.0)
        box.pack_start(self.lbl, True, True, 0)

        self.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
        )
        self.connect("enter-notify-event", lambda *_: self._set_hov(True))
        self.connect("leave-notify-event", lambda *_: self._set_hov(False))
        self.connect("button-press-event", self._on_click)
        self.refresh()

    def _set_hov(self, v):
        self._hover = v
        self.da.queue_draw()
        return False

    def set_checked(self, val: bool):
        self.checked = bool(val)
        self.da.queue_draw()

    def _on_click(self, *_):
        self.checked = not self.checked
        self.da.queue_draw()
        self.on_change(self.checked)
        return True

    def refresh(self):
        p = self.get_palette()
        txt = tr(self.get_lang(), self.label_key)
        self.lbl.set_markup(f"<span font_desc='{FONT} 14px' foreground='{p['text_primary']}'>{GLib.markup_escape_text(txt)}</span>")
        self.da.queue_draw()

    def _on_draw(self, w, cr):
        p = self.get_palette()
        if self.checked:
            set_cairo_color(cr, p["accent_hover"] if self._hover else p["accent"])
            rounded_rect(cr, 1, 1, 18, 18, 4.0)
            cr.fill()
            icons.draw_checkmark_glyph(cr, 10.0, 10.0, p["accent_fg"])
        else:
            set_cairo_color(cr, p["btn_hover"] if self._hover else p["input_bg"])
            rounded_rect(cr, 1.5, 1.5, 17, 17, 4.0)
            cr.fill_preserve()
            set_cairo_color(cr, p["text_primary"] if self._hover else p["toggle_off_border"])
            cr.set_line_width(1.2)
            cr.stroke()
        return False


class Win11RadioItem(Gtk.EventBox):
    def __init__(self, label_key: str, get_palette_fn, get_lang_fn, on_select):
        super().__init__()
        self.label_key = label_key
        self.get_palette = get_palette_fn
        self.get_lang = get_lang_fn
        self.on_select = on_select
        self.selected = False
        self._hover = False

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.set_border_width(10)
        self.add(box)

        self.dot = Gtk.DrawingArea()
        self.dot.set_size_request(20, 20)
        self.dot.connect("draw", self._draw_dot)
        box.pack_start(self.dot, False, False, 0)

        self.lbl = Gtk.Label()
        self.lbl.set_xalign(0.0)
        box.pack_start(self.lbl, True, True, 0)

        self.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
        )
        self.connect("enter-notify-event", lambda *_: self._set_hov(True))
        self.connect("leave-notify-event", lambda *_: self._set_hov(False))
        self.connect("button-press-event", lambda *_: (self.on_select(), True)[1])
        self.refresh()

    def _set_hov(self, v):
        self._hover = v
        self.dot.queue_draw()
        return False

    def set_selected(self, sel: bool):
        self.selected = sel
        self.dot.queue_draw()

    def refresh(self):
        p = self.get_palette()
        txt = tr(self.get_lang(), self.label_key)
        self.lbl.set_markup(f"<span font_desc='{FONT} 14px' foreground='{p['text_primary']}'>{GLib.markup_escape_text(txt)}</span>")
        self.dot.queue_draw()

    def _draw_dot(self, w, cr):
        p = self.get_palette()
        cx, cy = 10.0, 10.0
        if self.selected:
            set_cairo_color(cr, p["accent"])
            cr.new_sub_path()
            cr.arc(cx, cy, 9.0, 0, 6.28318)
            cr.fill()
            set_cairo_color(cr, p["accent_fg"])
            cr.new_sub_path()
            cr.arc(cx, cy, 4.0, 0, 6.28318)
            cr.fill()
        else:
            set_cairo_color(cr, p["input_bg"])
            cr.new_sub_path()
            cr.arc(cx, cy, 8.5, 0, 6.28318)
            cr.fill_preserve()
            set_cairo_color(cr, p["text_muted"] if not self._hover else p["text_primary"])
            cr.set_line_width(1.2)
            cr.stroke()
        return False


class SettingsCard(Gtk.EventBox):
    """WinUI SettingsCard / ExpanderCard with rounded surface and 1px border."""

    HEADER_H = 68

    def __init__(self, get_palette_fn):
        super().__init__()
        self.get_palette = get_palette_fn
        self.vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(self.vbox)
        self.connect("draw", self._on_draw)

    def add_row(self, icon_fn=None, texts: Gtk.Widget = None, end: Gtk.Widget = None, end_margin: int = 13) -> Gtk.Box:
        """Fill the header: icon, texts and a control at the right."""
        row = Gtk.Box(spacing=0)
        row.set_size_request(-1, self.HEADER_H)
        if icon_fn:
            ico = Gtk.DrawingArea()
            ico.set_size_request(49, self.HEADER_H)
            ico.connect("draw", lambda w, cr: icon_fn(cr, 25, w.get_allocated_height() / 2.0, self.get_palette()["text_primary"]))
            row.pack_start(ico, False, False, 0)
        if texts:
            row.pack_start(texts, True, True, 0)
        if end:
            end.set_valign(Gtk.Align.CENTER)
            end.set_margin_end(end_margin)
            row.pack_end(end, False, False, 0)
        return row

    def _on_draw(self, w, cr):
        p = self.get_palette()
        aw, ah = w.get_allocated_width(), w.get_allocated_height()
        cr.save()
        rounded_rect(cr, 0, 0, aw, ah, 4.0)
        cr.clip()
        set_cairo_color(cr, p["card_bg"])
        cr.paint()
        if ah > self.HEADER_H:
            # Options of an open expander sit on a slightly different tone
            set_cairo_color(cr, p["card_body"])
            cr.rectangle(0, self.HEADER_H, aw, ah - self.HEADER_H)
            cr.fill()
            set_cairo_color(cr, p["card_border"])
            cr.rectangle(0, self.HEADER_H - 1, aw, 1)
            cr.fill()
        cr.restore()
        rounded_rect(cr, 0.5, 0.5, aw - 1.0, ah - 1.0, 3.5)
        set_cairo_color(cr, p["card_border"])
        cr.set_line_width(1.0)
        cr.stroke()
        return False


STYLE_KEYS = ("regular", "italic", "bold", "bold_italic")
STYLE_TR_MAP = {
    "regular": "style_regular",
    "italic": "style_italic",
    "bold": "style_bold",
    "bold_italic": "style_bold_italic",
}


def normalize_style_key(val: str) -> str:
    m = {
        "regular": "regular",
        "italic": "italic",
        "itálico": "italic",
        "bold": "bold",
        "negrito": "bold",
        "bold italic": "bold_italic",
        "negrito itálico": "bold_italic",
        "bold_italic": "bold_italic",
    }
    return m.get((val or "regular").strip().lower(), "regular")


class SettingsView(Gtk.Box):
    """Full in-window Settings view matching Win11 Notepad Settings."""

    def __init__(self, win_ctrl):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.ctrl = win_ctrl
        self._labels = []
        self._toggles = []
        self._radios = []
        self._cards = []
        self._syncing = False

        self.connect("draw", self._on_draw_bg)

        self.sw = Gtk.ScrolledWindow()
        # Scrolling sideways too: otherwise this page dictates the minimum window width
        self.sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.sw.get_style_context().add_class("np-settings-scroll")
        self.pack_start(self.sw, True, True, 0)

        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=56)
        outer.set_margin_start(52)
        outer.set_margin_end(52)
        outer.set_margin_top(28)
        outer.set_margin_bottom(32)
        self.sw.add(outer)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        outer.pack_start(left, True, True, 0)

        self.title_lbl = Gtk.Label(xalign=0)
        self.title_lbl.set_margin_bottom(10)
        left.pack_start(self.title_lbl, False, False, 0)

        # --- Appearance ---
        left.pack_start(self._sec_header("appearance"), False, False, 0)
        theme_card, theme_body, _ = self._make_expander_card(
            "app_theme", "app_theme_sub", icons.draw_palette_glyph, expanded=False
        )
        left.pack_start(theme_card, False, False, 0)

        self.radio_theme = {}
        for key, lkey in (("light", "theme_light"), ("dark", "theme_dark"), ("system", "theme_system")):
            r = Win11RadioItem(lkey, lambda: self.ctrl.palette, lambda: self.ctrl.lang, lambda k=key: self._set_theme(k))
            r.set_margin_start(39)
            theme_body.pack_start(r, False, False, 0)
            self.radio_theme[key] = r
            self._radios.append(r)

        # --- Language selector card ---
        lang_card = SettingsCard(lambda: self.ctrl.palette)
        self._cards.append(lang_card)
        self.cb_lang = Gtk.ComboBoxText()
        cur_lang = self.ctrl.config.get("language", "en")
        for idx, (code, name) in enumerate(LANGUAGES):
            self.cb_lang.append_text(name)
            if code == cur_lang:
                self.cb_lang.set_active(idx)
        if self.cb_lang.get_active() < 0:
            self.cb_lang.set_active(0)
        self.cb_lang.connect("changed", self._on_lang_changed)
        lang_card.vbox.pack_start(
            lang_card.add_row(icons.draw_globe_glyph, self._card_texts("app_language", "app_language_sub"), self.cb_lang), False, False, 0)
        left.pack_start(lang_card, False, False, 0)

        # --- Use system title bar checkbox card ---
        tb_card = SettingsCard(lambda: self.ctrl.palette)
        self._cards.append(tb_card)
        self.chk_sys_titlebar = Win11CheckBox(
            bool(self.ctrl.config.get("use_system_title_bar", False)),
            "use_sys_titlebar",
            lambda: self.ctrl.palette,
            lambda: self.ctrl.lang,
            self._on_sys_titlebar_changed,
        )
        self.chk_sys_titlebar.set_valign(Gtk.Align.CENTER)
        tb_card.vbox.pack_start(tb_card.add_row(icons.draw_window_glyph, self.chk_sys_titlebar), False, False, 0)
        left.pack_start(tb_card, False, False, 0)

        # --- Text formatting ---
        left.pack_start(self._sec_header("text_formatting"), False, False, 0)
        font_card, font_body, _ = self._make_expander_card(
            "font", "", icons.draw_font_glyph, expanded=False
        )
        left.pack_start(font_card, False, False, 0)

        fgrid = Gtk.Grid(column_spacing=16, row_spacing=10)
        fgrid.set_margin_start(36)
        fgrid.set_margin_end(12)
        font_body.pack_start(fgrid, False, False, 4)

        fgrid.attach(self._muted_lbl("family"), 0, 0, 1, 1)
        self.cb_family = Gtk.ComboBoxText()
        families = self._list_font_families()
        cur_fam = self.ctrl.config.get("font_family", "Consolas")
        if cur_fam not in families:
            families.insert(0, cur_fam)
        for idx, fam in enumerate(families):
            self.cb_family.append_text(fam)
            if fam == cur_fam:
                self.cb_family.set_active(idx)
        self.cb_family.set_hexpand(True)
        self.cb_family.connect("changed", self._on_font_changed)
        fgrid.attach(self.cb_family, 1, 0, 1, 1)

        fgrid.attach(self._muted_lbl("style"), 0, 1, 1, 1)
        self.cb_style = Gtk.ComboBoxText()
        self._populate_style_combo()
        self.cb_style.connect("changed", self._on_font_changed)
        fgrid.attach(self.cb_style, 1, 1, 1, 1)

        fgrid.attach(self._muted_lbl("size"), 0, 2, 1, 1)
        self.cb_size = Gtk.ComboBoxText()
        sizes = [8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24, 26, 28, 36, 48, 72]
        cur_sz = int(self.ctrl.config.get("font_size", 11))
        for idx, sz in enumerate(sizes):
            self.cb_size.append_text(str(sz))
            if sz == cur_sz:
                self.cb_size.set_active(idx)
        self.cb_size.connect("changed", self._on_font_changed)
        fgrid.attach(self.cb_size, 1, 2, 1, 1)

        self.font_preview = Gtk.Label()
        self.font_preview.set_margin_top(10)
        self.font_preview.set_margin_bottom(6)
        self.font_preview.set_line_wrap(True)
        font_body.pack_start(self.font_preview, False, False, 0)

        t_wrap = Win11Toggle(
            self.ctrl.config.get("word_wrap", True),
            lambda: self.ctrl.palette, lambda: self.ctrl.lang,
            self._set_word_wrap,
        )
        self._toggles.append(t_wrap)
        left.pack_start(self._make_toggle_card("word_wrap", "word_wrap_sub", icons.draw_wrap_glyph, t_wrap), False, False, 0)

        t_fmt = Win11Toggle(
            self.ctrl.config.get("formatting_enabled", True),
            lambda: self.ctrl.palette, lambda: self.ctrl.lang,
            self._set_formatting,
        )
        self._toggles.append(t_fmt)
        left.pack_start(self._make_toggle_card("formatting", "formatting_sub", icons.draw_format_glyph, t_fmt), False, False, 0)

        # --- Opening Notepad ---
        left.pack_start(self._sec_header("opening_notepad"), False, False, 0)
        open_card = SettingsCard(lambda: self.ctrl.palette)
        self._cards.append(open_card)
        self.cb_open = Gtk.ComboBoxText()
        self._populate_open_combo()
        self.cb_open.connect("changed", self._on_open_mode_changed)
        open_card.vbox.pack_start(
            open_card.add_row(icons.draw_open_external_glyph, self._card_texts("opening_files", "opening_files_sub"), self.cb_open), False, False, 0)
        left.pack_start(open_card, False, False, 0)

        start_card, start_body, _ = self._make_expander_card(
            "when_starts", "", icons.draw_window_glyph, expanded=False
        )
        left.pack_start(start_card, False, False, 0)
        self.radio_startup = {}
        for key, lkey in (("restore", "start_restore"), ("new_window", "start_new_window")):
            r = Win11RadioItem(lkey, lambda: self.ctrl.palette, lambda: self.ctrl.lang, lambda k=key: self._set_startup(k))
            r.set_margin_start(39)
            start_body.pack_start(r, False, False, 0)
            self.radio_startup[key] = r
            self._radios.append(r)

        t_rec = Win11Toggle(
            self.ctrl.config.get("recent_files_enabled", True),
            lambda: self.ctrl.palette, lambda: self.ctrl.lang,
            lambda v: self.ctrl.config.set("recent_files_enabled", v),
        )
        self._toggles.append(t_rec)
        left.pack_start(self._make_toggle_card("recent_files", "recent_files_sub", icons.draw_clock_glyph, t_rec), False, False, 0)

        t_sb = Win11Toggle(
            self.ctrl.config.get("status_bar_visible", True),
            lambda: self.ctrl.palette, lambda: self.ctrl.lang,
            self._set_statusbar,
        )
        self._toggles.append(t_sb)
        left.pack_start(self._make_toggle_card("status_bar", "status_bar_sub", icons.draw_status_bar_glyph, t_sb), False, False, 0)

        # Right column: About this app
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        right.set_size_request(294, -1)
        right.set_margin_top(75)
        outer.pack_start(right, False, False, 0)

        self.about_title = Gtk.Label(xalign=0)
        self._labels.append(("strong", self.about_title, "about_app"))
        right.pack_start(self.about_title, False, False, 0)

        self.about_ver = self._muted_lbl("about_desc")
        self.about_ver.set_line_wrap(True)
        self.about_ver.set_max_width_chars(42)
        self.about_ver.set_margin_top(9)
        right.pack_start(self.about_ver, False, False, 0)

        self.b_help = Gtk.Button()
        self.b_help.get_style_context().add_class("np-btn-sec")
        self.b_help.set_halign(Gtk.Align.START)
        self.b_help.set_margin_top(20)
        self.b_help.connect("clicked", lambda *_: self.ctrl.show_help_dialog())
        right.pack_start(self.b_help, False, False, 0)

        self.refresh_theme()

    def _populate_style_combo(self):
        self._syncing = True
        self.cb_style.remove_all()
        cur_k = normalize_style_key(self.ctrl.config.get("font_style", "regular"))
        lang = self.ctrl.lang
        for idx, k in enumerate(STYLE_KEYS):
            self.cb_style.append_text(tr(lang, STYLE_TR_MAP[k]))
            if k == cur_k:
                self.cb_style.set_active(idx)
        self._syncing = False

    def _populate_open_combo(self):
        self._syncing = True
        self.cb_open.remove_all()
        lang = self.ctrl.lang
        self.cb_open.append_text(tr(lang, "open_new_tab"))
        self.cb_open.append_text(tr(lang, "open_new_window"))
        self.cb_open.set_active(0 if self.ctrl.config.get("open_files_mode", "new_tab") == "new_tab" else 1)
        self._syncing = False

    def _list_font_families(self):
        ctx = self.get_pango_context()
        names = sorted({f.get_name() for f in ctx.list_families()})
        preferred = ["Consolas", "Cascadia Code", "Cascadia Mono", "Courier New", "Lucida Console", "Noto Mono", "Segoe UI", "Segoe UI Variable"]
        return [f for f in preferred if f in names] + [f for f in names if f not in preferred]

    def _sec_header(self, key: str):
        lbl = Gtk.Label(xalign=0)
        self._labels.append(("sec", lbl, key))
        lbl.set_margin_top(8)
        lbl.set_margin_bottom(9)
        return lbl

    def _muted_lbl(self, key: str):
        lbl = Gtk.Label(xalign=0)
        self._labels.append(("muted", lbl, key))
        return lbl

    def _card_texts(self, title_key: str, sub_key: str):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_valign(Gtk.Align.CENTER)
        t_lbl = Gtk.Label(xalign=0)
        self._labels.append(("card_title", t_lbl, title_key))
        box.pack_start(t_lbl, False, False, 0)
        if sub_key:
            s_lbl = Gtk.Label(xalign=0)
            self._labels.append(("card_sub", s_lbl, sub_key))
            box.pack_start(s_lbl, False, False, 0)
        return box

    def _make_toggle_card(self, title_key: str, sub_key: str, icon_fn, toggle_w: Win11Toggle):
        card = SettingsCard(lambda: self.ctrl.palette)
        self._cards.append(card)
        card.vbox.pack_start(card.add_row(icon_fn, self._card_texts(title_key, sub_key), toggle_w, end_margin=14), False, False, 0)
        return card

    def _make_expander_card(self, title_key: str, sub_key: str, icon_fn, expanded: bool = False):
        card = SettingsCard(lambda: self.ctrl.palette)
        self._cards.append(card)

        hdr_eb = Gtk.EventBox()
        state = {"open": expanded}
        chev = Gtk.DrawingArea()
        chev.set_size_request(16, 16)
        chev.connect("draw", lambda w, cr: icons.draw_chevron(cr, 8, 8, "up" if state["open"] else "down", 3.5, self.ctrl.palette["text_primary"]))
        hdr_eb.set_visible_window(False)
        hdr_eb.add(card.add_row(icon_fn, self._card_texts(title_key, sub_key), chev, end_margin=17))
        card.vbox.pack_start(hdr_eb, False, False, 0)

        rev = Gtk.Revealer()
        rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        rev.set_transition_duration(150)
        rev.set_reveal_child(expanded)
        card.vbox.pack_start(rev, False, False, 0)

        body_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        body_wrap.set_margin_bottom(8)
        body_wrap.set_margin_top(4)
        rev.add(body_wrap)

        def _toggle(*_):
            state["open"] = not state["open"]
            rev.set_reveal_child(state["open"])
            chev.queue_draw()
            return True

        hdr_eb.connect("button-press-event", _toggle)
        return card, body_wrap, rev

    def _on_draw_bg(self, w, cr):
        set_cairo_color(cr, self.ctrl.palette["win_bg"])
        cr.paint()
        return False

    def _set_theme(self, mode: str):
        self.ctrl.config.set("theme", mode)
        self.ctrl.apply_theme()

    def _on_lang_changed(self, cb):
        if self._syncing:
            return
        idx = cb.get_active()
        if 0 <= idx < len(LANGUAGES):
            self.ctrl.set_language(LANGUAGES[idx][0])

    def _on_sys_titlebar_changed(self, val: bool):
        self.ctrl.set_use_system_title_bar(val)

    def _on_open_mode_changed(self, cb):
        if self._syncing:
            return
        self.ctrl.config.set("open_files_mode", "new_tab" if cb.get_active() == 0 else "new_window")

    def _set_startup(self, mode: str):
        self.ctrl.config.set("startup_mode", mode)
        self.refresh_theme()

    def _set_word_wrap(self, val: bool):
        self.ctrl.config.set("word_wrap", val)
        doc = self.ctrl.current_doc()
        if doc:
            doc.word_wrap = val
            self.ctrl.apply_editor_font_and_wrap()

    def _set_formatting(self, val: bool):
        self.ctrl.config.set("formatting_enabled", val)
        self.ctrl.menubar.queue_draw()

    def _set_statusbar(self, val: bool):
        self.ctrl.config.set("status_bar_visible", val)
        self.ctrl.update_statusbar_visibility()

    def _on_font_changed(self, *_):
        if self._syncing:
            return
        fam = self.cb_family.get_active_text() or "Consolas"
        st_idx = self.cb_style.get_active()
        st_key = STYLE_KEYS[st_idx] if 0 <= st_idx < len(STYLE_KEYS) else "regular"
        try:
            sz = int(self.cb_size.get_active_text() or "11")
        except ValueError:
            sz = 11
        self.ctrl.config.set("font_family", fam)
        self.ctrl.config.set("font_style", st_key)
        self.ctrl.config.set("font_size", sz)
        self._update_font_preview()
        self.ctrl.apply_editor_font_and_wrap()

    def _update_font_preview(self):
        fam = self.ctrl.config.get("font_family", "Consolas")
        st_key = normalize_style_key(self.ctrl.config.get("font_style", "regular"))
        sz = int(self.ctrl.config.get("font_size", 11))
        fd = Pango.FontDescription(fam)
        fd.set_size(sz * Pango.SCALE)
        if st_key in ("bold", "bold_italic"):
            fd.set_weight(Pango.Weight.BOLD)
        if st_key in ("italic", "bold_italic"):
            fd.set_style(Pango.Style.ITALIC)
        p = self.ctrl.palette
        txt = tr(self.ctrl.lang, "font_preview_text")
        self.font_preview.set_markup(
            f"<span font_desc='{GLib.markup_escape_text(fd.to_string())}' foreground='{p['text_primary']}'>{GLib.markup_escape_text(txt)}</span>"
        )

    def refresh_language(self):
        self._populate_style_combo()
        self._populate_open_combo()
        self.refresh_theme()

    def refresh_theme(self):
        p = self.ctrl.palette
        lang = self.ctrl.lang
        self.title_lbl.set_markup(f"<span font_desc='{FONT} SemiBold 40px' foreground='{p['text_primary']}'>{GLib.markup_escape_text(tr(lang, 'settings'))}</span>")
        self.b_help.set_label(tr(lang, "help_shortcuts"))
        for kind, lbl, key in self._labels:
            txt = tr(lang, key)
            if kind == "sec":
                lbl.set_markup(f"<span font_desc='{FONT} 14px' foreground='{p['text_primary']}'>{GLib.markup_escape_text(txt)}</span>")
            elif kind == "strong":
                lbl.set_markup(f"<span font_desc='{FONT} Bold 13.5px' foreground='{p['text_primary']}'>{GLib.markup_escape_text(txt)}</span>")
            elif kind == "card_title":
                lbl.set_markup(f"<span font_desc='{FONT} 14px' foreground='{p['text_primary']}'>{GLib.markup_escape_text(txt)}</span>")
            elif kind == "card_sub":
                lbl.set_markup(f"<span font_desc='{FONT} 12px' foreground='{p['text_secondary']}'>{GLib.markup_escape_text(txt)}</span>")
            elif kind == "muted":
                lbl.set_markup(f"<span font_desc='{FONT} 14px' foreground='{p['text_primary']}'>{GLib.markup_escape_text(txt)}</span>")

        cur_t = self.ctrl.config.get("theme", "system")
        for k, r in self.radio_theme.items():
            r.set_selected(k == cur_t)
            r.refresh()
        cur_s = self.ctrl.config.get("startup_mode", "restore")
        for k, r in self.radio_startup.items():
            r.set_selected(k == cur_s)
            r.refresh()
        self.chk_sys_titlebar.set_checked(bool(self.ctrl.config.get("use_system_title_bar", False)))
        self.chk_sys_titlebar.refresh()
        for tg in self._toggles:
            tg.refresh_palette()
        for c in self._cards:
            c.queue_draw()
        self._update_font_preview()
        self.queue_draw()
