"""Document model, encoding/line-ending I/O, and undo/redo manager."""
import os
import re
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango
from .i18n import tr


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
            text = raw.decode("cp1252", errors="replace")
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
        return out_text.encode("cp1252", errors="replace")
    return out_text.encode("utf-8")


class UndoManager:
    """Simple coalescing text undo/redo stack for Gtk.TextBuffer."""

    def __init__(self, buf: Gtk.TextBuffer):
        self.buf = buf
        self.undo_stack = []
        self.redo_stack = []
        self.recording = True
        self._last_kind = None
        self._last_end = -1
        buf.connect("insert-text", self._on_insert)
        buf.connect("delete-range", self._on_delete)

    def _on_insert(self, buf, loc, text, length):
        if not self.recording:
            return
        pos = loc.get_offset()
        # Coalesce consecutive single-char non-newline typing
        if (
            self._last_kind == "ins"
            and self.undo_stack
            and len(text) == 1
            and text not in ("\n", " ", "\t")
            and pos == self._last_end
        ):
            kind, old_pos, old_text = self.undo_stack[-1]
            self.undo_stack[-1] = (kind, old_pos, old_text + text)
            self._last_end = pos + len(text)
        else:
            self.undo_stack.append(("ins", pos, text))
            self._last_kind = "ins"
            self._last_end = pos + len(text)
        self.redo_stack.clear()

    def _on_delete(self, buf, start, end):
        if not self.recording:
            return
        p1, p2 = start.get_offset(), end.get_offset()
        if p1 == p2:
            return
        deleted = buf.get_text(start, end, False)
        if (
            self._last_kind == "del"
            and self.undo_stack
            and len(deleted) == 1
            and p2 == self.undo_stack[-1][1]
        ):
            kind, old_pos, old_text = self.undo_stack[-1]
            self.undo_stack[-1] = (kind, p1, deleted + old_text)
        else:
            self.undo_stack.append(("del", p1, deleted))
            self._last_kind = "del"
        self.redo_stack.clear()

    def can_undo(self) -> bool:
        return bool(self.undo_stack)

    def can_redo(self) -> bool:
        return bool(self.redo_stack)

    def undo(self):
        if not self.undo_stack:
            return False
        kind, pos, text = self.undo_stack.pop()
        self.recording = False
        self._last_kind = None
        try:
            if kind == "ins":
                it1 = self.buf.get_iter_at_offset(pos)
                it2 = self.buf.get_iter_at_offset(pos + len(text))
                self.buf.delete(it1, it2)
                self.buf.place_cursor(self.buf.get_iter_at_offset(pos))
                self.redo_stack.append(("ins", pos, text))
            else:
                it = self.buf.get_iter_at_offset(pos)
                self.buf.insert(it, text)
                self.buf.place_cursor(self.buf.get_iter_at_offset(pos + len(text)))
                self.redo_stack.append(("del", pos, text))
        finally:
            self.recording = True
        return True

    def redo(self):
        if not self.redo_stack:
            return False
        kind, pos, text = self.redo_stack.pop()
        self.recording = False
        self._last_kind = None
        try:
            if kind == "ins":
                it = self.buf.get_iter_at_offset(pos)
                self.buf.insert(it, text)
                self.buf.place_cursor(self.buf.get_iter_at_offset(pos + len(text)))
                self.undo_stack.append(("ins", pos, text))
            else:
                it1 = self.buf.get_iter_at_offset(pos)
                it2 = self.buf.get_iter_at_offset(pos + len(text))
                self.buf.delete(it1, it2)
                self.buf.place_cursor(self.buf.get_iter_at_offset(pos))
                self.undo_stack.append(("del", pos, text))
        finally:
            self.recording = True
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
        self.saved_text = text

        self.buf = Gtk.TextBuffer()
        self._ensure_tags()
        if text:
            self.buf.set_text(text)
        self.undo_mgr = UndoManager(self.buf)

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
            self.buf.create_tag("link", foreground="#4cc2ff", underline=Pango.Underline.SINGLE)
            self.buf.create_tag("h1", weight=Pango.Weight.BOLD, scale=1.65)
            self.buf.create_tag("h2", weight=Pango.Weight.BOLD, scale=1.40)
            self.buf.create_tag("h3", weight=Pango.Weight.BOLD, scale=1.25)
            self.buf.create_tag("h4", weight=Pango.Weight.BOLD, scale=1.12)
            self.buf.create_tag("h5", weight=Pango.Weight.BOLD, scale=1.05)
            self.buf.create_tag("h6", weight=Pango.Weight.SEMIBOLD, scale=1.0)
            self.buf.create_tag("find_match", background="#6b4c00")
            self.buf.create_tag("find_match_active", background="#b07b00")

    def get_text(self) -> str:
        return self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), True)

    def get_display_title(self, lang: str = "en") -> str:
        if self.file_path:
            return os.path.basename(self.file_path)
        txt = self.get_text().strip()
        if txt:
            first_line = txt.splitlines()[0].strip()
            if first_line:
                # Strip leading markdown markers for cleaner title if formatted
                clean = re.sub(r"^#{1,6}\s+", "", first_line)
                if clean:
                    return clean[:42]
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
            return f"AA  {tr(lang, 'formatted')}"
        if self.mode == "markdown_syntax":
            return f"M↓  {tr(lang, 'markdown_syntax')}"
        return tr(lang, "plain_text")

    def mark_saved(self, path: str = None):
        if path is not None:
            self.file_path = path
        self.saved_text = self.get_text()
        self.modified = False
