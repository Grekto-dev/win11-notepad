"""Windows 11 Notepad Status Bar (32px tall, Ln/Col, Char Count, Format Mode, Zoom, EOL, Encoding)."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk, Pango, PangoCairo
from .theme import set_cairo_color, rounded_rect
from .document import LINE_ENDINGS, get_encoding_label
from .i18n import tr
from . import icons


class Win11StatusBar(Gtk.DrawingArea):
    HEIGHT = 32
    FONT = "Segoe UI Variable 12px"
    TEXT_X = {"lncol": 22, "zoom": 12, "eol": 12, "enc": 12}   # others: 9

    def __init__(self, win_ctrl):
        super().__init__()
        self.ctrl = win_ctrl
        self.set_size_request(-1, self.HEIGHT)
        self.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("leave-notify-event", self._on_leave)
        self.connect("button-press-event", self._on_press)

        self._hover_seg = None
        self._segments = []  # (id, x, w, text)

    def _compute_segments(self, w: int):
        doc = self.ctrl.current_doc()
        if not doc:
            return []
        lang = self.ctrl.lang
        ln, col = doc.get_cursor_line_col()
        sel_cnt, total_cnt = doc.get_char_counts()
        if sel_cnt > 0:
            char_txt = tr(lang, "char_sel", sel=sel_cnt, total=total_cnt)
        elif total_cnt <= 1:
            char_txt = tr(lang, "char_one", n=total_cnt)
        else:
            char_txt = tr(lang, "char_many", n=total_cnt)

        fmt_txt = doc.get_status_format_label(lang)
        zoom_txt = f"{doc.zoom}%"
        eol_txt = LINE_ENDINGS.get(doc.line_ending, ("Windows (CRLF)",))[0]
        enc_txt = get_encoding_label(doc.encoding, lang)

        ln_txt = tr(lang, "ln_col", ln=ln, col=col)

        # Measured at 689 and 1068 px; in between the wider columns give way gradually
        t = max(0.0, min(1.0, (w - 689) / 379.0))
        n = max(0.0, min(1.0, (w - 420) / 269.0))
        x_enc = w - round(104 + 34 * n + 6 * t)
        x_eol = x_enc - round(110 + 19 * n + 39 * t)
        x_zoom = x_eol - round(54 + 14 * n)
        x_ch = max(96, 23 + self._text_width(ln_txt) + 11)
        w_ch = max(round(128 + 80 * t), 9 + self._text_width(char_txt) + 12)
        x_fmt = x_ch + w_ch
        # In a narrow window the middle items give way instead of overlapping
        left = [("lncol", 0, min(x_ch, x_zoom), ln_txt)]
        if x_fmt <= x_zoom:
            left.append(("chars", x_ch, w_ch, char_txt))
            if x_zoom - x_fmt >= 110:
                left.append(("format", x_fmt, x_zoom - x_fmt, fmt_txt))

        return left + [
            ("zoom", x_zoom, x_eol - x_zoom, zoom_txt),
            ("eol", x_eol, x_enc - x_eol, eol_txt),
            ("enc", x_enc, w - x_enc, enc_txt),
        ]

    def _text_width(self, text: str) -> int:
        layout = self.create_pango_layout(text)
        layout.set_font_description(Pango.FontDescription(self.FONT))
        return layout.get_pixel_size()[0]

    def _hit(self, x: float):
        for seg in self._segments:
            sid, sx, sw, _ = seg
            if sx <= x <= sx + sw:
                return seg
        return None

    def _on_leave(self, *_):
        if self._hover_seg is not None:
            self._hover_seg = None
            self.queue_draw()
        return False

    def _on_motion(self, widget, event):
        hit = self._hit(event.x)
        nid = hit[0] if hit and hit[0] != "chars" else None
        if nid != self._hover_seg:
            self._hover_seg = nid
            self.queue_draw()
        return False

    def _on_press(self, widget, event):
        if event.button != 1:
            return False
        hit = self._hit(event.x)
        if not hit:
            return False
        sid, sx, sw, _ = hit
        if sid in ("lncol", "format", "zoom", "eol", "enc"):
            self.ctrl.on_statusbar_click(sid, sx)
            return True
        return False

    def _on_draw(self, widget, cr):
        w = self.get_allocated_width()
        h = self.HEIGHT
        p = self.ctrl.palette

        set_cairo_color(cr, p["layer_bg"] if self.ctrl.looks_active else p["layer_inactive"])
        cr.rectangle(0, 1, w, h - 1)
        cr.fill()
        set_cairo_color(cr, p["statusbar_sep"])
        cr.rectangle(0, 0, w, 1.0)
        cr.fill()

        self._segments = self._compute_segments(w)
        for idx, (sid, sx, sw, txt) in enumerate(self._segments):
            if idx > 0:
                set_cairo_color(cr, p["statusbar_div"])
                cr.rectangle(sx, 8, 1.0, 16.0)
                cr.fill()

            if self._hover_seg == sid:
                set_cairo_color(cr, p["btn_hover"])
                rounded_rect(cr, sx + 3, 3, max(10, sw - 6), h - 5, 4.0)
                cr.fill()

            cr.save()
            cr.rectangle(sx + 6, 0, max(10, sw - 10), h)
            cr.clip()
            tx = sx + self.TEXT_X.get(sid, 9)
            color = p["text_secondary"]
            mode = self.ctrl.current_doc().mode
            if sid == "format" and mode != "plain":
                # In Markdown this item switches between the two views
                color = p["text_primary"]
                draw = icons.draw_formatted_view_glyph if mode == "markdown_formatted" else icons.draw_syntax_view_glyph
                draw(cr, tx + 5, h / 2.0, color)
                tx += 19
            layout = PangoCairo.create_layout(cr)
            layout.set_font_description(Pango.FontDescription(self.FONT))
            layout.set_text(txt, -1)
            _, lh = layout.get_pixel_size()
            set_cairo_color(cr, color)
            cr.move_to(tx, (h + 1 - lh) / 2.0)
            PangoCairo.show_layout(cr, layout)
            cr.restore()

        return False
