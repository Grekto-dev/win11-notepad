"""Clean-room Markdown formatting and syntax <-> formatted converter.

Opening and saving must not rewrite the user's file, so parse_markdown() and
serialize_buffer_to_markdown() are exact inverses: anything the formatted view does
not understand stays in the text as it was typed.
"""
import re
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango

HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")
INLINE_TAGS = ("bold", "italic", "strike")
# How a leading "•" is written back: "-" (also the default), "*" or a literal "•"
BULLET_TAGS = {"bullet_dash": "-", "bullet_star": "*", "bullet_literal": "•"}
LINK_PREFIX = "link:"
# Font size and row height of each entry of the headings menu, in pixels
HEADING_MENU = [
    ("h1", 36, 51), ("h2", 30, 59), ("h3", 23.5, 54), ("h4", 19.5, 56), ("h5", 18, 56), ("h6", 16, 57), ("body", 14, 40),
]
# Size of each heading relative to the text, measured on Windows with 14.67 px text:
# 36, 32, 29, 24.67, 23.33 and 18.67 px
HEADING_SCALE = {"h1": 2.4545, "h2": 2.1818, "h3": 1.9773, "h4": 1.6818, "h5": 1.5909, "h6": 1.2727}
BULLET_INDENT_EM = 1.84   # distance from the bullet to its text


def is_highlight_tag(tag) -> bool:
    """Search highlights are the only tags that are not part of the document."""
    return (tag.get_property("name") or "").startswith("find_match")


def link_tag(buf: Gtk.TextBuffer, url: str):
    """Return the tag that marks a link to url, creating it on first use."""
    name = LINK_PREFIX + url
    tag = buf.get_tag_table().lookup(name)
    if tag is None:
        base = buf.get_tag_table().lookup("link").get_property("foreground-rgba")
        tag = buf.create_tag(name, foreground_rgba=base, underline=Pango.Underline.SINGLE)
    return tag


def is_list_line(doc) -> bool:
    """True when the line of the cursor starts with a bullet or a number."""
    buf = doc.buf
    ls = buf.get_iter_at_line(buf.get_iter_at_mark(buf.get_insert()).get_line())
    le = ls.copy()
    le.forward_chars(40)
    return bool(re.match(r"\s*([-*+•]|\d+\.)\s", buf.get_text(ls, le, True)))


def get_active_inline_states(buf: Gtk.TextBuffer) -> dict:
    """Return active inline formatting tags and heading at cursor/selection."""
    ins = buf.get_iter_at_mark(buf.get_insert())
    tt = buf.get_tag_table()
    res = {"bold": False, "italic": False, "strike": False, "heading": "body"}
    for name in ("bold", "italic", "strike"):
        tag = tt.lookup(name)
        if tag and ins.has_tag(tag):
            res[name] = True
    for h in HEADING_TAGS:
        tag = tt.lookup(h)
        if tag and ins.has_tag(tag):
            res["heading"] = h
            break
    return res


def toggle_inline_tag(doc, tag_name: str):
    """Toggle bold/italic/strike on selection (or word/empty) and ensure markdown mode."""
    buf = doc.buf
    if doc.mode == "plain":
        doc.mode = "markdown_formatted"

    if doc.mode == "markdown_syntax":
        markers = {"bold": "**", "italic": "*", "strike": "~~"}
        m = markers.get(tag_name, "")
        if not m:
            return
        bounds = buf.get_selection_bounds()
        if bounds:
            s, e = bounds
            txt = buf.get_text(s, e, True)
            so, eo = s.get_offset(), e.get_offset()
            buf.delete(s, e)
            buf.insert(buf.get_iter_at_offset(so), f"{m}{txt}{m}")
        else:
            pos = buf.get_iter_at_mark(buf.get_insert()).get_offset()
            buf.insert(buf.get_iter_at_offset(pos), m + m)
            buf.place_cursor(buf.get_iter_at_offset(pos + len(m)))
        return

    tag = buf.get_tag_table().lookup(tag_name)
    if not tag:
        return
    bounds = buf.get_selection_bounds()
    if bounds:
        s, e = bounds
        if s.has_tag(tag):
            buf.remove_tag(tag, s, e)
        else:
            buf.apply_tag(tag, s, e)
    else:
        # Toggle on current line or empty: apply to word if inside word
        ins = buf.get_iter_at_mark(buf.get_insert())
        w_start = ins.copy()
        w_end = ins.copy()
        if not w_start.starts_word() and w_start.inside_word():
            w_start.backward_word_start()
        if not w_end.ends_word() and w_end.inside_word():
            w_end.forward_word_end()
        if w_start.get_offset() < w_end.get_offset():
            if w_start.has_tag(tag):
                buf.remove_tag(tag, w_start, w_end)
            else:
                buf.apply_tag(tag, w_start, w_end)


def apply_heading(doc, level_key: str):
    """Apply H1..H6 or body to current line(s)."""
    buf = doc.buf
    if doc.mode == "plain":
        doc.mode = "markdown_formatted"
    ins = buf.get_iter_at_mark(buf.get_insert())
    line_idx = ins.get_line()
    ls = buf.get_iter_at_line(line_idx)
    le = ls.copy()
    if not le.ends_line():
        le.forward_to_line_end()

    if doc.mode == "markdown_syntax":
        line_txt = buf.get_text(ls, le, True)
        stripped = re.sub(r"^#{1,6}\s*", "", line_txt)
        prefix = "" if level_key == "body" else ("#" * int(level_key[1:]) + " ")
        so = ls.get_offset()
        buf.delete(ls, le)
        buf.insert(buf.get_iter_at_offset(so), prefix + stripped)
        return

    tt = buf.get_tag_table()
    for h in HEADING_TAGS:
        t = tt.lookup(h)
        if t and ls.has_tag(t):
            buf.remove_tag(t, ls, le)
    if level_key in HEADING_TAGS:
        t = tt.lookup(level_key)
        if t:
            buf.apply_tag(t, ls, le)


def clear_formatting(doc):
    """Remove all rich formatting tags on selection or whole line."""
    buf = doc.buf
    bounds = buf.get_selection_bounds()
    if bounds:
        s, e = bounds
    else:
        ins = buf.get_iter_at_mark(buf.get_insert())
        s = buf.get_iter_at_line(ins.get_line())
        e = s.copy()
        if not e.ends_line():
            e.forward_to_line_end()
    tags = []
    buf.get_tag_table().foreach(lambda t, *_: tags.append(t))
    for t in tags:
        if (t.get_property("name") or "") in BULLET_TAGS or is_highlight_tag(t):
            continue
        nxt = s.copy()
        if s.has_tag(t) or (nxt.forward_to_tag_toggle(t) and nxt.compare(e) < 0):
            buf.remove_tag(t, s, e)


def toggle_list(doc, numbered: bool = False):
    """Toggle bullet or numbered list prefix on current line(s)."""
    buf = doc.buf
    if doc.mode == "plain":
        doc.mode = "markdown_formatted"
    bounds = buf.get_selection_bounds()
    if bounds:
        start_line = bounds[0].get_line()
        end_line = bounds[1].get_line()
    else:
        start_line = end_line = buf.get_iter_at_mark(buf.get_insert()).get_line()

    formatted = doc.mode == "markdown_formatted"
    for idx, ln in enumerate(range(start_line, end_line + 1), start=1):
        ls = buf.get_iter_at_line(ln)
        le = ls.copy()
        if not le.ends_line():
            le.forward_to_line_end()
        line_txt = buf.get_text(ls, le, True)
        # Only the list marker changes, so the formatting of the line survives
        bullet = re.match(r"^\s*([-*+•]\s+)", line_txt)
        number = re.match(r"^\s*(\d+\.\s+)", line_txt)
        old = bullet or number
        if numbered:
            marker = "" if number else f"{idx}. "
        else:
            marker = "" if bullet else ("• " if formatted else "- ")
        base = ls.get_offset()
        pos = base + (old.start(1) if old else 0)
        if old:
            buf.delete(buf.get_iter_at_offset(pos), buf.get_iter_at_offset(base + old.end(1)))
        if marker:
            buf.insert(buf.get_iter_at_offset(pos), marker)
            tag = buf.get_tag_table().lookup("bullet_dash")
            if marker == "• " and tag:
                buf.apply_tag(tag, buf.get_iter_at_offset(pos), buf.get_iter_at_offset(pos + 1))


def indent_line(doc, increase: bool = True):
    buf = doc.buf
    ln = buf.get_iter_at_mark(buf.get_insert()).get_line()
    ls = buf.get_iter_at_line(ln)
    le = ls.copy()
    if not le.ends_line():
        le.forward_to_line_end()
    txt = buf.get_text(ls, le, True)
    off = ls.get_offset()
    if increase:
        buf.insert(ls, "  ")
    elif txt.startswith("  "):
        buf.delete(ls, buf.get_iter_at_offset(off + 2))
    elif txt.startswith("\t"):
        buf.delete(ls, buf.get_iter_at_offset(off + 1))


def insert_table_markdown(doc, cols: int, rows: int, col_word: str = "Column"):
    """Insert a clean Markdown table at cursor."""
    if doc.mode == "plain":
        doc.mode = "markdown_formatted"
    cols = max(1, min(20, cols))
    rows = max(1, min(50, rows))
    header = "| " + " | ".join(f"{col_word} {i+1}" for i in range(cols)) + " |"
    sep = "| " + " | ".join("---" for _ in range(cols)) + " |"
    body = "\n".join("| " + " | ".join("   " for _ in range(cols)) + " |" for _ in range(rows))
    table_str = f"\n{header}\n{sep}\n{body}\n"
    buf = doc.buf
    buf.insert_at_cursor(table_str)


def _tag_intervals(buf: Gtk.TextBuffer, tag):
    """Offsets (start, end) of every stretch of text that carries tag."""
    it = buf.get_start_iter()
    start = 0 if it.has_tag(tag) else None
    while it.forward_to_tag_toggle(tag):
        if start is None:
            start = it.get_offset()
        else:
            yield start, it.get_offset()
            start = None
    if start is not None:
        yield start, buf.get_char_count()


def serialize_buffer_to_markdown(buf: Gtk.TextBuffer) -> str:
    """Convert formatted TextBuffer tags into Markdown text."""
    text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
    tags = []
    buf.get_tag_table().foreach(lambda t, *_: tags.append(t))

    events = {}   # offset -> [(state key, value)], endings before beginnings
    for tag in tags:
        name = tag.get_property("name") or ""
        if name in INLINE_TAGS:
            key, value = name, True
        elif name in HEADING_TAGS:
            key, value = "heading", int(name[1:])
        elif name in BULLET_TAGS:
            key, value = "bullet", BULLET_TAGS[name]
        elif name.startswith(LINK_PREFIX):
            key, value = "link", name[len(LINK_PREFIX):]
        else:
            continue
        for a, b in _tag_intervals(buf, tag):
            events.setdefault(a, []).append((key, value))
            events.setdefault(b, []).insert(0, (key, None))
    order = sorted(events)
    state = {"heading": None, "bullet": None, "link": None, "bold": None, "italic": None, "strike": None}
    nxt = 0

    def inline():
        return state["link"], state["strike"], state["bold"], state["italic"]

    out = []
    ls = 0
    for line in text.split("\n"):
        le = ls + len(line)
        while nxt < len(order) and order[nxt] <= ls:
            state.update(events[order[nxt]])
            nxt += 1
        prefix = "#" * state["heading"] + " " if state["heading"] else ""
        pos = ls
        if line.startswith("• "):
            prefix += state["bullet"] or ("•" if state["heading"] else "-")
            pos += 1
        segs = []   # [text, inline state]
        while True:
            end = order[nxt] if nxt < len(order) and order[nxt] < le else le
            if end > pos:
                if segs and segs[-1][1] == inline():
                    segs[-1][0] += text[pos:end]
                else:
                    segs.append([text[pos:end], inline()])
                pos = end
            if end == le:
                break
            state.update(events[order[nxt]])
            nxt += 1
        for seg, (link, strike, bold, italic) in segs:
            if link:
                seg = f"[{seg}]({link})"
            if strike:
                seg = f"~~{seg}~~"
            if bold or italic:
                mark = "*" * (2 * bool(bold) + bool(italic))
                seg = f"{mark}{seg}{mark}"
            prefix += seg
        out.append(prefix)
        ls = le + 1
    return "\n".join(out)


_INLINE = re.compile(
    r"\*\*\*(.+?)\*\*\*|\*\*(.+?)\*\*|\*([^*]+?)\*|~~(.+?)~~|\[([^\[\]]+)\]\(([^()\s]+)\)"
)
_INLINE_NAMES = {1: ("bold", "italic"), 2: ("bold",), 3: ("italic",), 4: ("strike",)}


def parse_markdown(md_text: str):
    """Return (visible text, [(tag name, start, end)]) for the formatted view."""
    parts = []
    runs = []
    off = 0

    def emit(chunk):
        nonlocal off
        parts.append(chunk)
        off += len(chunk)

    for idx, line in enumerate(md_text.split("\n")):
        if idx:
            emit("\n")
        start = off
        heading = re.match(r"(#{1,6}) (?=.)", line)
        if heading:
            line = line[heading.end():]
        elif line[:2] in ("- ", "* ", "• "):
            name = {"-": "bullet_dash", "*": "bullet_star", "•": "bullet_literal"}[line[0]]
            runs.append((name, off, off + 1))
            emit("• ")
            line = line[2:]
        pos = 0
        for m in _INLINE.finditer(line):
            emit(line[pos:m.start()])
            s = off
            if m.group(6):
                emit(m.group(5))
                runs.append((LINK_PREFIX + m.group(6), s, off))
            else:
                emit(m.group(m.lastindex))
                runs.extend((name, s, off) for name in _INLINE_NAMES[m.lastindex])
            pos = m.end()
        emit(line[pos:])
        if heading:
            runs.append((f"h{len(heading.group(1))}", start, off))
    return "".join(parts), runs


def load_markdown_into_formatted_buffer(buf: Gtk.TextBuffer, md_text: str):
    """Show Markdown source as rich text."""
    text, runs = parse_markdown(md_text)
    buf.set_text(text)
    tt = buf.get_tag_table()
    for name, a, b in runs:
        tag = link_tag(buf, name[len(LINK_PREFIX):]) if name.startswith(LINK_PREFIX) else tt.lookup(name)
        if tag:
            buf.apply_tag(tag, buf.get_iter_at_offset(a), buf.get_iter_at_offset(b))
