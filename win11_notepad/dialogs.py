"""Windows 11 ContentDialog overlays (smoke backdrop + rounded card + footer) & Page Setup dialog."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango
from .theme import ease_out_cubic, set_cairo_color, rounded_rect
from .i18n import tr


class SmokeDialogOverlay(Gtk.DrawingArea):
    """Full-window smoke backdrop hosting a centered WinUI ContentDialog card."""

    def __init__(self, win_ctrl):
        super().__init__()
        self.ctrl = win_ctrl
        self.overlay_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.overlay_box.set_halign(Gtk.Align.FILL)
        self.overlay_box.set_valign(Gtk.Align.FILL)
        self._active_card = None
        self._anim_t = 0.0
        self._anim_id = 0
        self._on_esc = None
        self._on_dismiss = None

    def ask(self, win_overlay: Gtk.Overlay, palette: dict, title: str, message: str, choices: list) -> str:
        """Show a question and wait for the answer, without freezing the interface.

        choices is a list of (id, label); the first one is the accent button. Escape,
        another dialog or closing the window answer "cancel".
        """
        card, body, footer = _make_card_container(lambda: palette, width=440)
        body.pack_start(_title_lbl(title, palette), False, False, 0)
        body.pack_start(_body_lbl(message, palette), False, False, 0)
        loop = GLib.MainLoop()
        answer = ["cancel"]

        def choose(_btn, cid):
            answer[0] = cid
            self.dismiss()

        buttons = []
        for i, (cid, label) in enumerate(choices):
            b = Gtk.Button(label=label)
            b.get_style_context().add_class("np-btn-sec" if i else "np-btn-accent")
            b.connect("clicked", choose, cid)
            footer.pack_start(b, True, True, 0)
            buttons.append(b)
        self.show_dialog(win_overlay, card)
        self._on_dismiss = loop.quit
        buttons[0].grab_focus()
        loop.run()
        return answer[0]

    def show_dialog(self, win_overlay: Gtk.Overlay, card_widget: Gtk.Widget, on_esc=None):
        """Show a ContentDialog card centered over a smoke dim layer inside the main overlay."""
        self.dismiss()
        self._on_esc = on_esc

        self._host = Gtk.Overlay()
        self._host.set_halign(Gtk.Align.FILL)
        self._host.set_valign(Gtk.Align.FILL)

        self._smoke = Gtk.DrawingArea()
        self._smoke.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self._smoke.connect("draw", self._draw_smoke)
        self._smoke.connect("button-press-event", lambda *_: True)
        self._host.add(self._smoke)

        self._card_holder = Gtk.Box()
        self._card_holder.set_halign(Gtk.Align.CENTER)
        self._card_holder.set_valign(Gtk.Align.CENTER)
        self._card_holder.add(card_widget)
        self._host.add_overlay(self._card_holder)

        self._active_card = self._host
        win_overlay.add_overlay(self._host)
        self._host.show_all()

        self._anim_t = 0.0
        start_ms = GLib.get_monotonic_time() // 1000

        def _tick():
            if not self._active_card:
                self._anim_id = 0
                return False
            now = GLib.get_monotonic_time() // 1000
            p = min(1.0, (now - start_ms) / 150.0)
            self._anim_t = ease_out_cubic(p)
            self._smoke.queue_draw()
            self._card_holder.set_opacity(self._anim_t)
            if p >= 1.0:
                self._anim_id = 0
                return False
            return True

        self._anim_id = GLib.timeout_add(16, _tick)

    def dismiss(self):
        if self._anim_id:
            GLib.source_remove(self._anim_id)
            self._anim_id = 0
        if self._active_card:
            parent = self._active_card.get_parent()
            if parent:
                parent.remove(self._active_card)
            self._active_card.destroy()
            self._active_card = None
        self._on_esc = None
        on_dismiss, self._on_dismiss = self._on_dismiss, None
        if on_dismiss:
            on_dismiss()

    def is_open(self) -> bool:
        return self._active_card is not None

    def handle_escape(self) -> bool:
        if self._active_card:
            cb = self._on_esc
            self.dismiss()
            if cb:
                cb()
            return True
        return False

    def _draw_smoke(self, widget, cr):
        p = self.ctrl.palette
        r, g, b, a = p["smoke"]
        cr.set_source_rgba(r, g, b, a * self._anim_t)
        cr.paint()
        return False


def _make_card_container(get_palette_fn, width: int = 360):
    """Build a rounded WinUI ContentDialog card with top body and darker footer."""
    outer = Gtk.EventBox()
    outer.set_size_request(width, -1)

    vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    outer.add(vbox)

    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    body.set_border_width(24)
    vbox.pack_start(body, True, True, 0)

    footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    footer.set_border_width(18)
    footer.set_homogeneous(True)
    vbox.pack_start(footer, False, False, 0)

    def _draw(widget, cr):
        p = get_palette_fn()
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        fa = footer.get_allocation()
        fh = max(62, fa.height)

        # Shadow
        for s in (8, 5, 2):
            cr.set_source_rgba(0, 0, 0, 0.14 if p["is_dark"] else 0.06)
            rounded_rect(cr, -s * 0.4, s * 0.5, w + s * 0.8, h + s * 0.5, 9.0)
            cr.fill()

        cr.save()
        rounded_rect(cr, 0, 0, w, h, 8.0)
        cr.clip()
        set_cairo_color(cr, p["dialog_top"])
        cr.rectangle(0, 0, w, h - fh)
        cr.fill()
        set_cairo_color(cr, p["dialog_footer"])
        cr.rectangle(0, h - fh, w, fh)
        cr.fill()
        set_cairo_color(cr, p["menu_sep"])
        cr.rectangle(0, h - fh, w, 1.0)
        cr.fill()
        cr.restore()

        set_cairo_color(cr, p["dialog_border"])
        rounded_rect(cr, 0.5, 0.5, w - 1.0, h - 1.0, 8.0)
        cr.set_line_width(1.0)
        cr.stroke()
        return False

    outer.connect("draw", _draw)
    return outer, body, footer


def _title_lbl(text: str, palette: dict):
    lbl = Gtk.Label()
    lbl.set_xalign(0.0)
    lbl.set_markup(f"<span size='15000' weight='semibold' foreground='{palette['text_primary']}'>{GLib.markup_escape_text(text)}</span>")
    return lbl


def _body_lbl(text: str, palette: dict):
    lbl = Gtk.Label(label=text)
    lbl.set_xalign(0.0)
    lbl.set_line_wrap(True)
    lbl.set_max_width_chars(46)
    lbl.set_markup(f"<span size='10500' foreground='{palette['text_secondary']}'>{GLib.markup_escape_text(text)}</span>")
    return lbl


def show_save_prompt(overlay_mgr: SmokeDialogOverlay, win_overlay: Gtk.Overlay, palette: dict, filename: str, on_choice, lang: str = "en"):
    """Show 'Do you want to save changes to <filename>?' ContentDialog."""
    card, body, footer = _make_card_container(lambda: palette, width=380)
    body.pack_start(_title_lbl(tr(lang, "app_title"), palette), False, False, 0)
    body.pack_start(_body_lbl(tr(lang, "save_prompt", filename=filename), palette), False, False, 0)

    def choose(res):
        overlay_mgr.dismiss()
        on_choice(res)

    b_save = Gtk.Button(label=tr(lang, "save"))
    b_save.get_style_context().add_class("np-btn-accent")
    b_save.connect("clicked", lambda *_: choose("save"))

    b_dont = Gtk.Button(label=tr(lang, "dont_save"))
    b_dont.get_style_context().add_class("np-btn-sec")
    b_dont.connect("clicked", lambda *_: choose("discard"))

    b_cancel = Gtk.Button(label=tr(lang, "cancel"))
    b_cancel.get_style_context().add_class("np-btn-sec")
    b_cancel.connect("clicked", lambda *_: choose("cancel"))

    footer.pack_start(b_save, True, True, 0)
    footer.pack_start(b_dont, True, True, 0)
    footer.pack_start(b_cancel, True, True, 0)

    overlay_mgr.show_dialog(win_overlay, card, on_esc=lambda: on_choice("cancel"))
    b_save.grab_focus()


def show_goto_dialog(overlay_mgr: SmokeDialogOverlay, win_overlay: Gtk.Overlay, palette: dict, cur_line: int, max_line: int, on_goto, lang: str = "en"):
    card, body, footer = _make_card_container(lambda: palette, width=350)
    body.pack_start(_title_lbl(tr(lang, "goto_title"), palette), False, False, 0)
    body.pack_start(_body_lbl(tr(lang, "line_number"), palette), False, False, 0)

    entry = Gtk.Entry()
    entry.set_text(str(cur_line))
    entry.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "edit-clear-symbolic")
    entry.connect("icon-press", lambda e, *_: e.set_text(""))
    entry.get_style_context().add_class("np-entry")
    body.pack_start(entry, False, False, 0)

    err_lbl = Gtk.Label()
    err_lbl.set_xalign(0.0)
    body.pack_start(err_lbl, False, False, 0)

    def submit(*_):
        txt = entry.get_text().strip()
        try:
            n = int(txt)
            if 1 <= n <= max_line:
                overlay_mgr.dismiss()
                on_goto(n)
                return
        except ValueError:
            pass
        err_lbl.set_markup(f"<span size='9500' foreground='#ff6b6b'>{GLib.markup_escape_text(tr(lang, 'goto_err', max_line=max_line))}</span>")

    entry.connect("activate", submit)
    b_ok = Gtk.Button(label=tr(lang, "go_to"))
    b_ok.get_style_context().add_class("np-btn-accent")
    b_ok.connect("clicked", submit)

    b_cancel = Gtk.Button(label=tr(lang, "cancel"))
    b_cancel.get_style_context().add_class("np-btn-sec")
    b_cancel.connect("clicked", lambda *_: overlay_mgr.dismiss())

    footer.pack_start(b_ok, True, True, 0)
    footer.pack_start(b_cancel, True, True, 0)

    overlay_mgr.show_dialog(win_overlay, card)
    entry.grab_focus()
    entry.select_region(0, -1)


def show_link_dialog(overlay_mgr: SmokeDialogOverlay, win_overlay: Gtk.Overlay, palette: dict, initial_text: str, on_insert, lang: str = "en"):
    card, body, footer = _make_card_container(lambda: palette, width=370)
    body.pack_start(_title_lbl(tr(lang, "link_title"), palette), False, False, 0)
    body.pack_start(_body_lbl(tr(lang, "display_text"), palette), False, False, 0)

    e_text = Gtk.Entry()
    e_text.set_placeholder_text(tr(lang, "link_text_ph"))
    e_text.set_text(initial_text)
    e_text.get_style_context().add_class("np-entry")
    body.pack_start(e_text, False, False, 0)

    body.pack_start(_body_lbl(tr(lang, "address"), palette), False, False, 0)
    e_url = Gtk.Entry()
    e_url.set_placeholder_text(tr(lang, "link_url_ph"))
    e_url.get_style_context().add_class("np-entry")
    body.pack_start(e_url, False, False, 0)

    b_ok = Gtk.Button(label=tr(lang, "insert"))
    b_ok.get_style_context().add_class("np-btn-accent")
    b_ok.set_sensitive(False)

    def _changed(*_):
        b_ok.set_sensitive(bool(e_url.get_text().strip()))

    e_url.connect("changed", _changed)

    def submit(*_):
        url = e_url.get_text().strip()
        if url:
            txt = e_text.get_text().strip() or url
            overlay_mgr.dismiss()
            on_insert(txt, url)

    e_url.connect("activate", submit)
    b_ok.connect("clicked", submit)

    b_cancel = Gtk.Button(label=tr(lang, "cancel"))
    b_cancel.get_style_context().add_class("np-btn-sec")
    b_cancel.connect("clicked", lambda *_: overlay_mgr.dismiss())

    footer.pack_start(b_ok, True, True, 0)
    footer.pack_start(b_cancel, True, True, 0)

    overlay_mgr.show_dialog(win_overlay, card)
    (e_url if initial_text else e_text).grab_focus()


def show_table_dialog(overlay_mgr: SmokeDialogOverlay, win_overlay: Gtk.Overlay, palette: dict, on_insert, lang: str = "en"):
    card, body, footer = _make_card_container(lambda: palette, width=340)
    body.pack_start(_title_lbl(tr(lang, "insert_table"), palette), False, False, 0)

    body.pack_start(_body_lbl(tr(lang, "num_cols"), palette), False, False, 0)
    e_cols = Gtk.Entry()
    e_cols.set_text("3")
    e_cols.get_style_context().add_class("np-entry")
    body.pack_start(e_cols, False, False, 0)

    body.pack_start(_body_lbl(tr(lang, "num_rows"), palette), False, False, 0)
    e_rows = Gtk.Entry()
    e_rows.set_text("2")
    e_rows.get_style_context().add_class("np-entry")
    body.pack_start(e_rows, False, False, 0)

    def submit(*_):
        try:
            c = max(1, min(20, int(e_cols.get_text().strip())))
            r = max(1, min(50, int(e_rows.get_text().strip())))
        except ValueError:
            c, r = 3, 2
        overlay_mgr.dismiss()
        on_insert(c, r)

    b_ok = Gtk.Button(label=tr(lang, "insert"))
    b_ok.get_style_context().add_class("np-btn-accent")
    b_ok.connect("clicked", submit)

    b_cancel = Gtk.Button(label=tr(lang, "cancel"))
    b_cancel.get_style_context().add_class("np-btn-sec")
    b_cancel.connect("clicked", lambda *_: overlay_mgr.dismiss())

    footer.pack_start(b_ok, True, True, 0)
    footer.pack_start(b_cancel, True, True, 0)

    overlay_mgr.show_dialog(win_overlay, card)
    e_cols.grab_focus()
    e_cols.select_region(0, -1)


def show_info_dialog(overlay_mgr: SmokeDialogOverlay, win_overlay: Gtk.Overlay, palette: dict, title: str, message: str, lang: str = "en"):
    card, body, footer = _make_card_container(lambda: palette, width=400)
    body.pack_start(_title_lbl(title, palette), False, False, 0)
    body.pack_start(_body_lbl(message, palette), False, False, 0)
    b_ok = Gtk.Button(label=tr(lang, "ok"))
    b_ok.get_style_context().add_class("np-btn-accent")
    b_ok.connect("clicked", lambda *_: overlay_mgr.dismiss())
    footer.pack_start(b_ok, True, True, 0)
    overlay_mgr.show_dialog(win_overlay, card)
    b_ok.grab_focus()


class PageSetupDialog(Gtk.Dialog):
    """Win32-faithful Page Setup dialog with live page preview."""

    def __init__(self, parent: Gtk.Window, page_setup: dict, lang: str = "en"):
        super().__init__(title=tr(lang, "page_setup"), transient_for=parent, modal=True)
        self.set_default_size(500, 340)
        self.set_resizable(False)
        self.ps = dict(page_setup)

        box = self.get_content_area()
        box.set_border_width(14)
        box.set_spacing(10)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        box.pack_start(top, True, True, 0)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        top.pack_start(left, True, True, 0)

        f_paper = Gtk.Frame(label=f" {tr(lang, 'paper')} ")
        g_paper = Gtk.Grid(column_spacing=10, row_spacing=6)
        g_paper.set_border_width(8)
        f_paper.add(g_paper)
        g_paper.attach(Gtk.Label(label=tr(lang, "paper_size"), xalign=0), 0, 0, 1, 1)
        self.cb_paper = Gtk.ComboBoxText()
        for name in tr(lang, "papers"):
            self.cb_paper.append_text(name)
        idx_map = {"A4": 0, "Carta": 1, "Letter": 1, "A5": 2, "Ofício": 3, "Legal": 3}
        self.cb_paper.set_active(idx_map.get(self.ps.get("paper_size", "A4"), 0))
        self.cb_paper.set_hexpand(True)
        g_paper.attach(self.cb_paper, 1, 0, 1, 1)
        left.pack_start(f_paper, False, False, 0)

        mid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        left.pack_start(mid, False, False, 0)

        f_ori = Gtk.Frame(label=f" {tr(lang, 'orientation')} ")
        b_ori = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        b_ori.set_border_width(8)
        self.rb_port = Gtk.RadioButton.new_with_label_from_widget(None, tr(lang, "portrait"))
        self.rb_land = Gtk.RadioButton.new_with_label_from_widget(self.rb_port, tr(lang, "landscape"))
        if self.ps.get("orientation") == "landscape":
            self.rb_land.set_active(True)
        b_ori.pack_start(self.rb_port, False, False, 0)
        b_ori.pack_start(self.rb_land, False, False, 0)
        f_ori.add(b_ori)
        mid.pack_start(f_ori, False, False, 0)

        f_mar = Gtk.Frame(label=f" {tr(lang, 'margins_mm')} ")
        g_mar = Gtk.Grid(column_spacing=8, row_spacing=6)
        g_mar.set_border_width(8)
        f_mar.add(g_mar)
        self.e_ml = self._num_entry(self.ps.get("margin_left", 20))
        self.e_mr = self._num_entry(self.ps.get("margin_right", 20))
        self.e_mt = self._num_entry(self.ps.get("margin_top", 25))
        self.e_mb = self._num_entry(self.ps.get("margin_bottom", 25))
        g_mar.attach(Gtk.Label(label=tr(lang, "margin_left"), xalign=0), 0, 0, 1, 1)
        g_mar.attach(self.e_ml, 1, 0, 1, 1)
        g_mar.attach(Gtk.Label(label=tr(lang, "margin_right"), xalign=0), 2, 0, 1, 1)
        g_mar.attach(self.e_mr, 3, 0, 1, 1)
        g_mar.attach(Gtk.Label(label=tr(lang, "margin_top"), xalign=0), 0, 1, 1, 1)
        g_mar.attach(self.e_mt, 1, 1, 1, 1)
        g_mar.attach(Gtk.Label(label=tr(lang, "margin_bottom"), xalign=0), 2, 1, 1, 1)
        g_mar.attach(self.e_mb, 3, 1, 1, 1)
        mid.pack_start(f_mar, True, True, 0)

        g_hf = Gtk.Grid(column_spacing=10, row_spacing=6)
        g_hf.attach(Gtk.Label(label=tr(lang, "header"), xalign=0), 0, 0, 1, 1)
        self.e_hdr = Gtk.Entry(text=self.ps.get("header", "&f"))
        self.e_hdr.set_hexpand(True)
        g_hf.attach(self.e_hdr, 1, 0, 1, 1)
        g_hf.attach(Gtk.Label(label=tr(lang, "footer"), xalign=0), 0, 1, 1, 1)
        self.e_ftr = Gtk.Entry(text=self.ps.get("footer", tr(lang, "default_footer")))
        self.e_ftr.set_hexpand(True)
        g_hf.attach(self.e_ftr, 1, 1, 1, 1)
        left.pack_start(g_hf, False, False, 0)

        f_prev = Gtk.Frame(label=f" {tr(lang, 'preview')} ")
        self.preview = Gtk.DrawingArea()
        self.preview.set_size_request(140, 180)
        self.preview.connect("draw", self._draw_preview)
        f_prev.add(self.preview)
        top.pack_start(f_prev, False, False, 0)

        for w in (self.rb_port, self.rb_land, self.e_ml, self.e_mr, self.e_mt, self.e_mb):
            w.connect("toggled" if isinstance(w, Gtk.RadioButton) else "changed", lambda *_: self.preview.queue_draw())

        self.add_button(tr(lang, "ok"), Gtk.ResponseType.OK)
        self.add_button(tr(lang, "cancel"), Gtk.ResponseType.CANCEL)
        self.show_all()

    def _num_entry(self, val):
        e = Gtk.Entry()
        e.set_width_chars(5)
        e.set_text(str(int(val)))
        return e

    def _draw_preview(self, widget, cr):
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        land = self.rb_land.get_active()
        pw, ph = (112, 80) if land else (80, 112)
        px = (w - pw) / 2.0
        py = (h - ph) / 2.0
        cr.set_source_rgb(0.7, 0.7, 0.7)
        cr.rectangle(px + 2, py + 2, pw, ph)
        cr.fill()
        cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.rectangle(px, py, pw, ph)
        cr.fill_preserve()
        cr.set_source_rgb(0.4, 0.4, 0.4)
        cr.set_line_width(1.0)
        cr.stroke()
        # Dashed margin rectangle
        cr.set_source_rgb(0.6, 0.6, 0.6)
        cr.set_dash([2.0, 2.0])
        cr.rectangle(px + 10, py + 12, pw - 20, ph - 24)
        cr.stroke()
        cr.set_dash([])
        # Mock text lines
        cr.set_source_rgb(0.35, 0.35, 0.35)
        for ly in range(int(py + 18), int(py + ph - 18), 5):
            cr.rectangle(px + 14, ly, pw - 28, 1.5)
            cr.fill()
        return False

    def result(self) -> dict:
        def _f(e, d):
            try:
                return max(0.0, float(e.get_text().strip()))
            except ValueError:
                return d
        return {
            "paper_size": self.cb_paper.get_active_text() or "A4",
            "orientation": "landscape" if self.rb_land.get_active() else "portrait",
            "margin_left": _f(self.e_ml, 20.0),
            "margin_right": _f(self.e_mr, 20.0),
            "margin_top": _f(self.e_mt, 25.0),
            "margin_bottom": _f(self.e_mb, 25.0),
            "header": self.e_hdr.get_text(),
            "footer": self.e_ftr.get_text(),
        }
