"""Clean-room Markdown formatting and syntax <-> formatted converter."""
import re
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")
HEADING_LABELS = [
    ("h1", "Título", 24),
    ("h2", "Subtítulo", 20),
    ("h3", "Título", 17),
    ("h4", "Subtítulo", 15),
    ("h5", "Seção", 13),
    ("h6", "Subseção", 12),
    ("body", "Corpo", 13),
]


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
        if t:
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
    tt = buf.get_tag_table()
    for name in ("bold", "italic", "strike", "code", "link") + HEADING_TAGS:
        t = tt.lookup(name)
        if t:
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

    for idx, ln in enumerate(range(start_line, end_line + 1), start=1):
        ls = buf.get_iter_at_line(ln)
        le = ls.copy()
        if not le.ends_line():
            le.forward_to_line_end()
        line_txt = buf.get_text(ls, le, True)
        if numbered:
            if re.match(r"^\s*\d+\.\s+", line_txt):
                new_txt = re.sub(r"^(\s*)\d+\.\s+", r"\1", line_txt)
            else:
                new_txt = f"{idx}. " + re.sub(r"^(\s*)[-*+]\s+", r"\1", line_txt)
        else:
            if re.match(r"^\s*[-*+]\s+", line_txt):
                new_txt = re.sub(r"^(\s*)[-*+]\s+", r"\1", line_txt)
            else:
                new_txt = "• " + re.sub(r"^(\s*)\d+\.\s+", r"\1", line_txt) if doc.mode == "markdown_formatted" else "- " + line_txt
        off = ls.get_offset()
        buf.delete(ls, le)
        buf.insert(buf.get_iter_at_offset(off), new_txt)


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


def serialize_buffer_to_markdown(buf: Gtk.TextBuffer) -> str:
    """Convert formatted TextBuffer tags into clean Markdown text."""
    lines_out = []
    tt = buf.get_tag_table()
    total_lines = buf.get_line_count()
    for ln in range(total_lines):
        ls = buf.get_iter_at_line(ln)
        le = ls.copy()
        if not le.ends_line():
            le.forward_to_line_end()
        line_text = buf.get_text(ls, le, True)
        # Check heading tag at line start
        h_prefix = ""
        for idx, h in enumerate(HEADING_TAGS, start=1):
            t = tt.lookup(h)
            if t and ls.has_tag(t):
                h_prefix = "#" * idx + " "
                break
        # Inline spans
        spans = []
        cur = ls.copy()
        while cur.compare(le) < 0:
            nxt = cur.copy()
            nxt.forward_char()
            ch = buf.get_text(cur, nxt, True)
            b = bool(tt.lookup("bold") and cur.has_tag(tt.lookup("bold")))
            it = bool(tt.lookup("italic") and cur.has_tag(tt.lookup("italic")))
            st = bool(tt.lookup("strike") and cur.has_tag(tt.lookup("strike")))
            spans.append((ch, b, it, st))
            cur = nxt
        if len(spans) >= 2 and spans[0][0] == "•" and spans[1][0] == " ":
            spans[0] = ("-", False, False, False)
        out = []
        i = 0
        while i < len(spans):
            _, b, it, st = spans[i]
            j = i + 1
            while j < len(spans) and spans[j][1:] == (b, it, st):
                j += 1
            seg = "".join(s[0] for s in spans[i:j])
            if st:
                seg = f"~~{seg}~~"
            if b and it:
                seg = f"***{seg}***"
            elif b:
                seg = f"**{seg}**"
            elif it:
                seg = f"*{seg}*"
            out.append(seg)
            i = j
        lines_out.append(h_prefix + "".join(out))
    return "\n".join(lines_out)


def load_markdown_into_formatted_buffer(buf: Gtk.TextBuffer, md_text: str):
    """Parse basic Markdown syntax into rich TextBuffer tags."""
    raw_lines = md_text.splitlines()
    buf.set_text("")
    tt = buf.get_tag_table()
    for idx, line in enumerate(raw_lines):
        if idx > 0:
            buf.insert(buf.get_end_iter(), "\n")
        h_level = None
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            h_level = f"h{len(m.group(1))}"
            line = m.group(2)
        elif re.match(r"^[-*]\s+", line):
            line = "• " + line[2:]

        line_start_off = buf.get_char_count()
        # Parse inline **bold**, *italic*, ~~strike~~
        pos = 0
        pattern = re.compile(r"(\*\*\*.*?\*\*\*|\*\*.*?\*\*|\*[^*]+?\*|~~.*?~~)")
        for match in pattern.finditer(line):
            if match.start() > pos:
                buf.insert(buf.get_end_iter(), line[pos:match.start()])
            tok = match.group(0)
            tags = []
            if tok.startswith("***") and tok.endswith("***"):
                inner = tok[3:-3]
                tags = ["bold", "italic"]
            elif tok.startswith("**") and tok.endswith("**"):
                inner = tok[2:-2]
                tags = ["bold"]
            elif tok.startswith("~~") and tok.endswith("~~"):
                inner = tok[2:-2]
                tags = ["strike"]
            else:
                inner = tok[1:-1]
                tags = ["italic"]
            s_off = buf.get_char_count()
            buf.insert(buf.get_end_iter(), inner)
            e_off = buf.get_char_count()
            for tname in tags:
                t = tt.lookup(tname)
                if t:
                    buf.apply_tag(t, buf.get_iter_at_offset(s_off), buf.get_iter_at_offset(e_off))
            pos = match.end()
        if pos < len(line):
            buf.insert(buf.get_end_iter(), line[pos:])
        if h_level:
            t = tt.lookup(h_level)
            if t:
                buf.apply_tag(t, buf.get_iter_at_offset(line_start_off), buf.get_end_iter())
