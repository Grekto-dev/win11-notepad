"""Document model, encoding/line-ending I/O, and undo/redo manager."""
import codecs
import contextlib
import os
import re
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk, Pango
from . import markdown_engine as md
from .editor import font_extra_leading
from .fileio import file_signature
from .i18n import tr


def _cp1252_passthrough(err):
    """Keep the five byte values cp1252 leaves undefined, as Windows does, instead of losing them."""
    chunk = err.object[err.start:err.end]
    if isinstance(err, UnicodeDecodeError):
        return "".join(map(chr, chunk)), err.end
    return bytes(ord(c) if c in _CP1252_UNDEFINED else 0x3F for c in chunk), err.end


_CP1252_UNDEFINED = "\x81\x8d\x8f\x90\x9d"
codecs.register_error("notepad-cp1252", _cp1252_passthrough)


ENCODINGS = [
    ("UTF-8", "utf-8", False),
    ("UTF-8 com BOM", "utf-8-sig", True),
    ("UTF-16 LE", "utf-16-le", True),
    ("UTF-16 BE", "utf-16-be", True),
    ("ANSI", "cp1252", False),
]


def get_encoding_label(enc_key: str, lang: str = "en") -> str:
    if enc_key == "UTF-8 com BOM":
        return tr(lang, "utf8_bom")
    return enc_key

LINE_ENDINGS = {
    "CRLF": ("Windows (CRLF)", "\r\n"),
    "LF": ("Unix (LF)", "\n"),
    "CR": ("Macintosh (CR)", "\r"),
}


def detect_encoding_and_eol(raw: bytes):
    """Detect encoding and line ending from raw file bytes."""
    encoding = "UTF-8"
    text = None
    if raw.startswith(b"\xef\xbb\xbf"):
        encoding = "UTF-8 com BOM"
        text = raw.decode("utf-8-sig", errors="replace")
    elif raw.startswith(b"\xff\xfe"):
        encoding = "UTF-16 LE"
        text = raw[2:].decode("utf-16-le", errors="replace")
    elif raw.startswith(b"\xfe\xff"):
        encoding = "UTF-16 BE"
        text = raw[2:].decode("utf-16-be", errors="replace")
    else:
        try:
            text = raw.decode("utf-8")
            encoding = "UTF-8"
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="notepad-cp1252")
            encoding = "ANSI"

    if "\r\n" in text:
        eol = "CRLF"
    elif "\r" in text and "\n" not in text:
        eol = "CR"
    elif "\n" in text:
        eol = "LF"
    else:
        eol = "CRLF"

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return normalized, encoding, eol


def encode_text(text: str, encoding_name: str, eol_key: str) -> bytes:
    """Serialize text with requested line ending and encoding."""
    sep = LINE_ENDINGS.get(eol_key, LINE_ENDINGS["CRLF"])[1]
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    out_text = normalized.replace("\n", sep)
    if encoding_name == "UTF-8 com BOM":
        return b"\xef\xbb\xbf" + out_text.encode("utf-8")
    if encoding_name == "UTF-16 LE":
        return b"\xff\xfe" + out_text.encode("utf-16-le")
    if encoding_name == "UTF-16 BE":
        return b"\xfe\xff" + out_text.encode("utf-16-be")
    if encoding_name == "ANSI":
        return out_text.encode("cp1252", errors="notepad-cp1252")
    return out_text.encode("utf-8")


def lost_characters(text: str, encoding_name: str) -> str:
    """Characters of text that the encoding cannot store (only ANSI has any)."""
    if encoding_name != "ANSI":
        return ""
    try:
        text.encode("cp1252")
        return ""
    except UnicodeEncodeError:
        lost = []
        for ch in dict.fromkeys(text):
            if ch not in _CP1252_UNDEFINED:
                try:
                    ch.encode("cp1252")
                except UnicodeEncodeError:
                    lost.append(ch)
        return "".join(lost)


def read_document(path: str):
    """Read a file and return (text, encoding, line ending, disk signature)."""
    with open(path, "rb") as f:
        st = os.fstat(f.fileno())
        raw = f.read()
    return (*detect_encoding_and_eol(raw), (st.st_mtime_ns, st.st_size))


class UndoManager:
    """Coalescing undo/redo stack for Gtk.TextBuffer.

    Each entry is a list of operations [kind, position, text, runs] undone together;
    runs are the formatting tags of deleted text, relative to its position.
    """

    def __init__(self, buf: Gtk.TextBuffer):
        self.buf = buf
        self.undo_stack = []
        self.redo_stack = []
        self.recording = True
        self._last_kind = None
        self._last_end = -1
        self._group = None
        buf.connect("insert-text", self._on_insert)
        buf.connect("delete-range", self._on_delete)

    @contextlib.contextmanager
    def group(self):
        """Undo everything done inside the block in a single step."""
        if self._group is not None or not self.recording:
            yield
            return
        self._group = []
        try:
            yield
        finally:
            ops, self._group = self._group, None
            if ops:
                self.undo_stack.append(ops)
            self._last_kind = None

    def _push(self, op):
        if self._group is not None:
            self._group.append(op)
        else:
            self.undo_stack.append([op])
        self.redo_stack.clear()

    def _on_insert(self, buf, loc, text, length):
        if not self.recording:
            return
        pos = loc.get_offset()
        # Coalesce consecutive single-char non-newline typing
        if (
            self._last_kind == "ins"
            and self._group is None
            and self.undo_stack
            and len(text) == 1
            and text not in ("\n", " ", "\t")
            and pos == self._last_end
        ):
            self.undo_stack[-1][-1][2] += text
            self.redo_stack.clear()
        else:
            self._push(["ins", pos, text, []])
            self._last_kind = "ins"
        self._last_end = pos + len(text)

    def _on_delete(self, buf, start, end):
        if not self.recording:
            return
        p1, p2 = start.get_offset(), end.get_offset()
        if p1 == p2:
            return
        deleted = buf.get_text(start, end, False)
        runs = self._tag_runs(start, end)
        if (
            self._last_kind == "del"
            and self._group is None
            and self.undo_stack
            and len(deleted) == 1
            and p2 == self.undo_stack[-1][-1][1]
        ):
            op = self.undo_stack[-1][-1]
            op[1] = p1
            op[2] = deleted + op[2]
            op[3] = runs + [(t, a + 1, b + 1) for t, a, b in op[3]]
            self.redo_stack.clear()
        else:
            self._push(["del", p1, deleted, runs])
            self._last_kind = "del"

    @staticmethod
    def _tag_runs(start, end):
        base, stop = start.get_offset(), end.get_offset()
        runs = []
        it = start.copy()
        while it.get_offset() < stop:
            a = it.get_offset()
            tags = [t for t in it.get_tags() if not md.is_highlight_tag(t)]
            b = it.get_offset() if it.forward_to_tag_toggle(None) else stop
            b = min(b, stop)
            runs.extend((t, a - base, b - base) for t in tags)
            if b == stop:
                break
        return runs

    def can_undo(self) -> bool:
        return bool(self.undo_stack)

    def can_redo(self) -> bool:
        return bool(self.redo_stack)

    def _apply(self, op, insert: bool):
        kind, pos, text, runs = op
        if insert:
            self.buf.insert(self.buf.get_iter_at_offset(pos), text)
            if kind == "del":
                # Text put back in the middle of a formatted stretch must not inherit it
                self.buf.remove_all_tags(self.buf.get_iter_at_offset(pos), self.buf.get_iter_at_offset(pos + len(text)))
            for tag, a, b in runs:
                self.buf.apply_tag(tag, self.buf.get_iter_at_offset(pos + a), self.buf.get_iter_at_offset(pos + b))
            pos += len(text)
        else:
            self.buf.delete(self.buf.get_iter_at_offset(pos), self.buf.get_iter_at_offset(pos + len(text)))
        self.buf.place_cursor(self.buf.get_iter_at_offset(pos))

    def undo(self):
        if not self.undo_stack:
            return False
        ops = self.undo_stack.pop()
        self.recording = False
        self._last_kind = None
        try:
            for op in reversed(ops):
                self._apply(op, insert=op[0] == "del")
        finally:
            self.recording = True
        self.redo_stack.append(ops)
        return True

    def redo(self):
        if not self.redo_stack:
            return False
        ops = self.redo_stack.pop()
        self.recording = False
        self._last_kind = None
        try:
            for op in ops:
                self._apply(op, insert=op[0] == "ins")
        finally:
            self.recording = True
        self.undo_stack.append(ops)
        return True

    def clear(self):
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._last_kind = None


_TAB_SEQ = 0


class DocumentTab:
    """State and buffer for a single Notepad tab."""

    def __init__(self, text: str = "", file_path: str = None, mode: str = "plain", word_wrap: bool = True):
        global _TAB_SEQ
        _TAB_SEQ += 1
        self.tab_id = _TAB_SEQ
        self.file_path = file_path
        self.encoding = "UTF-8"
        self.line_ending = "CRLF"
        self.mode = mode  # "plain" | "markdown_formatted" | "markdown_syntax"
        self.zoom = 100
        self.word_wrap = word_wrap
        self.modified = False

        # What is on disk. saved_source is None when that is unknown or gone.
        self.saved_source = ""
        self.saved_encoding = self.encoding
        self.saved_line_ending = self.line_ending
        self.disk_sig = None
        self._saved_view = ""       # saved_source as this view shows it
        self._nul_char = None       # stands in for NUL, which GTK cannot hold

        self.revision = 0           # grows with every change to text or formatting
        self.on_changed = None      # called with the tab after each change
        self._loading = False
        self._source_cache = None

        self.buf = Gtk.TextBuffer()
        self._ensure_tags()
        self.undo_mgr = UndoManager(self.buf)
        self.buf.connect_after("changed", self._on_buffer_changed)
        self.buf.connect_after("apply-tag", self._on_tag_changed)
        self.buf.connect_after("remove-tag", self._on_tag_changed)
        if text:
            self.load_source(text)

        # Transient animation state for tab strip
        self.anim_width_scale = 1.0
        self.closing = False

    def _ensure_tags(self):
        tt = self.buf.get_tag_table()
        if tt.lookup("bold") is None:
            self.buf.create_tag("bold", weight=Pango.Weight.BOLD)
            self.buf.create_tag("italic", style=Pango.Style.ITALIC)
            self.buf.create_tag("strike", strikethrough=True)
            self.buf.create_tag("code", family="Consolas")
            self.buf.create_tag("link", foreground="#99ebff", underline=Pango.Underline.SINGLE)
            for name, scale in md.HEADING_SCALE.items():
                self.buf.create_tag(name, scale=scale)
            for name in md.BULLET_TAGS:
                self.buf.create_tag(name)
            self.buf.create_tag("find_match", background="#6b4c00")

    def style_tags(self, palette: dict, font: Pango.FontDescription, context: Pango.Context, left_margin: int):
        """Adapt the formatting to the theme, font and zoom in use."""
        tt = self.buf.get_tag_table()
        em = font.get_size() / Pango.SCALE * (1.0 if font.get_size_is_absolute() else 96 / 72)
        tt.lookup("find_match").set_property("background", palette["editor_match_bg"])
        link = Gdk.RGBA()
        link.parse(palette["link"])
        tt.foreach(lambda t, *_: t.set_property("foreground-rgba", link)
                   if (t.get_property("name") or "").startswith("link") else None)
        for name, scale in md.HEADING_SCALE.items():
            fd = font.copy()
            fd.set_absolute_size(em * scale * Pango.SCALE)
            tt.lookup(name).set_property("pixels-above-lines", font_extra_leading(context.get_metrics(fd, None)))
        # Bullets hang in the margin: the text and its wrapped lines start at the same column
        indent = round(md.BULLET_INDENT_EM * em)
        spacing = self._bullet_spacing(font, context, indent)
        above = font_extra_leading(context.get_metrics(font, None)) + round(em * 0.14)
        for name in md.BULLET_TAGS:
            tag = tt.lookup(name)
            tag.set_property("letter-spacing", spacing)
            tag.set_property("left-margin", left_margin)
            tag.set_property("indent", -indent)
            tag.set_property("weight", Pango.Weight.BOLD)
            tag.set_property("pixels-above-lines", above)

    @staticmethod
    def _bullet_spacing(font: Pango.FontDescription, context: Pango.Context, indent: int) -> int:
        """Letter spacing that puts the text after a bullet indent pixels from its start.

        Pango versions differ in how much of the spacing they keep at the start of a line,
        so its effect is measured.
        """
        layout = Pango.Layout.new(context)
        layout.set_font_description(font)
        layout.set_text("• x", -1)
        index = len("• ".encode())

        def text_start(spacing):
            attrs = Pango.AttrList()
            for attr in (Pango.attr_letter_spacing_new(spacing), Pango.attr_weight_new(Pango.Weight.BOLD)):
                attr.end_index = len("•".encode())
                attrs.insert(attr)
            layout.set_attributes(attrs)
            return layout.index_to_pos(index).x

        probe = 100 * Pango.SCALE
        base = text_start(0)
        gain = (text_start(probe) - base) / probe
        return max(0, round((indent * Pango.SCALE - base) / gain)) if gain > 0 else 0

    # ---------------- Content and saved state ----------------
    def load_source(self, text: str, mode: str = None, strict: bool = False):
        """Replace the content with file text, without recording undo steps.

        With strict, Markdown that the formatted view could not write back exactly
        is opened in the syntax view instead.
        """
        self.mode = mode or self.mode
        self._nul_char = next(c for c in "\u2400\ue000\uf8ff" if c not in text) if "\0" in text else None
        self._loading = True
        self.undo_mgr.recording = False
        try:
            if self.mode == "markdown_formatted":
                md.load_markdown_into_formatted_buffer(self.buf, self._to_view(text))
                if strict and self._serialize() != text:
                    self.mode = "markdown_syntax"
            if self.mode != "markdown_formatted":
                self.buf.set_text(self._to_view(text))
            self.buf.place_cursor(self.buf.get_start_iter())
        finally:
            self.undo_mgr.recording = True
            self._loading = False
        self.undo_mgr.clear()
        self.revision += 1
        self._rebase()
        self.refresh_modified()

    def _to_view(self, text: str) -> str:
        return text.replace("\0", self._nul_char) if self._nul_char else text

    def _serialize(self) -> str:
        text = md.serialize_buffer_to_markdown(self.buf) if self.mode == "markdown_formatted" else self.get_text()
        return text.replace(self._nul_char, "\0") if self._nul_char else text

    def source_text(self) -> str:
        """The text as it goes to disk, with formatting written as Markdown."""
        key = (self.revision, self.mode)
        if self._source_cache is None or self._source_cache[0] != key:
            self._source_cache = (key, self._serialize())
        return self._source_cache[1]

    def _rebase(self):
        """Recompute how the saved content looks in the current view."""
        if self.saved_source is None:
            self._saved_view = None
        else:
            view = self._to_view(self.saved_source)
            self._saved_view = md.parse_markdown(view)[0] if self.mode == "markdown_formatted" else view

    def mark_saved(self, path: str = None, sig=None):
        """Record the current content as what is on disk."""
        if path is not None:
            self.file_path = path
        self.set_saved_state(self.source_text(), self.encoding, self.line_ending, sig)

    def set_saved_state(self, source, encoding: str, line_ending: str, sig=None):
        """Describe the file on disk; source None means it is gone or not trusted."""
        self.saved_source = source
        self.saved_encoding = encoding
        self.saved_line_ending = line_ending
        self.disk_sig = sig if sig is not None else (file_signature(self.file_path) if self.file_path else None)
        self._rebase()
        self.refresh_modified()

    def forget_saved_state(self, sig=None):
        """The buffer no longer matches any known file content: keep it as unsaved work."""
        self.saved_source = None
        self.disk_sig = sig
        self._rebase()
        self.refresh_modified()

    def refresh_modified(self):
        if self.file_path is None:
            self.modified = self.buf.get_char_count() > 0
        elif self.saved_source is None:
            self.modified = True
        elif (self.encoding, self.line_ending) != (self.saved_encoding, self.saved_line_ending):
            self.modified = True
        # The length settles almost every keystroke without copying the whole text
        elif self.buf.get_char_count() != len(self._saved_view) or self.get_text() != self._saved_view:
            self.modified = True
        else:
            self.modified = self.mode == "markdown_formatted" and self.source_text() != self.saved_source

    def notify_changed(self):
        self.refresh_modified()
        if self.on_changed:
            self.on_changed(self)

    def _on_buffer_changed(self, *_):
        if not self._loading:
            self.revision += 1
            self.notify_changed()

    def _on_tag_changed(self, buf, tag, *_):
        if not self._loading and not md.is_highlight_tag(tag):
            self.revision += 1
            self.notify_changed()

    def get_text(self) -> str:
        return self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), True)

    def get_display_title(self, lang: str = "en") -> str:
        if self.file_path:
            return os.path.basename(self.file_path)
        # First non-blank line, read in small pieces because this runs on every redraw
        it = self.buf.get_start_iter()
        for _ in range(100):
            end = it.copy()
            end.forward_chars(200)
            first_line = self.buf.get_text(it, end, True).split("\n")[0].strip()
            if first_line:
                # Strip leading markdown markers for cleaner title if formatted
                clean = re.sub(r"^#{1,6}\s+", "", first_line)
                if clean:
                    return clean[:42]
            if not it.forward_line():
                break
        return tr(lang, "untitled")

    def get_prompt_filename(self, lang: str = "en") -> str:
        if self.file_path:
            return os.path.basename(self.file_path)
        base = self.get_display_title(lang)
        ext = ".md" if self.mode != "plain" else ".txt"
        return base + ext

    def get_cursor_line_col(self):
        ins = self.buf.get_insert()
        it = self.buf.get_iter_at_mark(ins)
        return it.get_line() + 1, it.get_line_offset() + 1

    def get_char_counts(self):
        total = self.buf.get_char_count()
        bounds = self.buf.get_selection_bounds()
        if bounds:
            s, e = bounds
            sel = abs(e.get_offset() - s.get_offset())
            return sel, total
        return 0, total

    def get_status_format_label(self, lang: str = "en") -> str:
        if self.mode == "markdown_formatted":
            return tr(lang, "formatted")
        if self.mode == "markdown_syntax":
            return tr(lang, "markdown_syntax")
        return tr(lang, "plain_text")
