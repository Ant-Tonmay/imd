"""Markdown rendering module for imd.

Implements Strategy pattern for different markdown elements.
"""
import re
import utility
import config


INLINE = re.compile(
    r"\\(?P<esc>[\\`*_{}\[\]()#+\-.!|~<>])"
    r"|(?P<tick>`+)(?P<code>.+?)(?<!`)(?P=tick)(?!`)"
    r"|!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]*)[^)]*\)"
    r"|\[(?P<text>(?:[^\[\]]|\[[^\]]*\])+)\]\((?P<url>[^)\s]*)[^)]*\)"
    r"|<(?P<auto>(?:https?://|mailto:)[^>\s]+)>"
    r"|(?P<b>\*\*|(?<!\w)__)(?=\S)(?P<bold>.+?)(?<=\S)(?P=b)"
    r"|~~(?=\S)(?P<strike>.+?)(?<=\S)~~"
    r"|\*(?=[^\s*])(?P<em1>.+?)(?<=[^\s*])\*"
    r"|(?<!\w)_(?=[^\s_])(?P<em2>.+?)(?<=[^\s_])_(?!\w)"
)

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*([^`]*)$")
HEADING = re.compile(r"^ {0,3}(#{1,6})(?:\s+(.*?))?(?:\s+#+)?\s*$")
RULE = re.compile(r"^ {0,3}([-*_])(?:\s*\1){2,}\s*$")
QUOTE = re.compile(r"^ {0,3}> ?")
ITEM = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])(?:\s+(.*))?$")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")


def cells(text, src, styles=frozenset()):
    """Create cell list from text with given styles."""
    return [(" " if c == "\t" else c, styles, src) for c in text]


def inline(text, src, styles=frozenset()):
    """Parse inline markdown elements."""
    out, pos = [], 0
    for m in INLINE.finditer(text):
        out += cells(text[pos:m.start()], src, styles)
        g = m.groupdict()
        if g["esc"]:
            out += cells(g["esc"], src, styles)
        elif g["code"] is not None:
            out += cells(g["code"], src, styles | {"code"})
        elif g["alt"] is not None:
            out += cells("[image: %s]" % (g["alt"] or g["src"]), src, styles | {"dim"})
        elif g["text"] is not None:
            out += inline(g["text"], src, styles | {"link"})
            out += cells(" (%s)" % g["url"], src, styles | {"dim"})
        elif g["auto"]:
            out += cells(g["auto"], src, styles | {"link"})
        elif g["bold"] is not None:
            out += inline(g["bold"], src, styles | {"bold"})
        elif g["strike"] is not None:
            out += inline(g["strike"], src, styles | {"strike"})
        else:
            out += inline(g["em1"] or g["em2"], src, styles | {"italic"})
        pos = m.end()
    out += cells(text[pos:], src, styles)
    return out


def _split_breaks(content):
    """Split content on line breaks."""
    part = []
    for cell in content:
        if cell[0] == "\n":
            yield part
            part = []
        else:
            part.append(cell)
    yield part


def wrapped(content, width, first=(), rest=()):
    """Wrap cells with a prefix on the first row and another on later rows."""
    rows = []
    for part in _split_breaks(content):
        offset = 0
        while True:
            prefix = list(first if not rows else rest)
            room = max(width - sum(utility.char_width(c[0]) for c in prefix), 2)
            chars = [c[0] for c in part[offset:]]
            start, end = utility.wrap_spans(chars, room)[0]
            piece = part[offset:offset + end]
            src = piece[0][2] if piece else (prefix[0][2] if prefix else 0)
            rows.append((prefix + piece, src))
            offset += end
            if offset >= len(part):
                break
    return rows


def table_cells(line):
    """Parse table cell contents from a line."""
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def is_table(lines, i):
    """Check if line i starts a table."""
    return (i + 1 < len(lines) and "|" in lines[i] and "|" in lines[i + 1]
            and bool(TABLE_SEP.match(lines[i + 1])))


def starts_block(lines, i):
    """Check if line i starts a block element."""
    line = lines[i]
    return (not line.strip() or FENCE.match(line) or HEADING.match(line)
            or RULE.match(line) or QUOTE.match(line) or ITEM.match(line)
            or is_table(lines, i))


def render_table(lines, i, base, width):
    """Render a markdown table."""
    header = table_cells(lines[i])
    n = len(header)
    aligns = []
    for spec in table_cells(lines[i + 1]):
        left, right = spec.startswith(":"), spec.endswith(":")
        aligns.append("c" if left and right else "r" if right else "l")
    aligns = (aligns + ["l"] * n)[:n]
    data = [(header, i)]
    j = i + 2
    while j < len(lines) and "|" in lines[j] and lines[j].strip():
        data.append(((table_cells(lines[j]) + [""] * n)[:n], j))
        j += 1
    parsed = [[inline(c, base + src, frozenset({"bold"}) if k == 0 else frozenset())
            for c in row] for k, (row, src) in enumerate(data)]
    widths = [max(1, max(sum(utility.char_width(c[0]) for c in row[col]) for row in parsed))
            for col in range(n)]
    avail = max(width - (3 * n + 1), n)
    while sum(widths) > avail and max(widths) > 2:
        widths[widths.index(max(widths))] -= 1

    def border(left, mid, right, src):
        text = left + mid.join("\u2500" * (w + 2) for w in widths) + right
        return (cells(utility.clip(text, width), src, frozenset({"dim"})), src)

    rows = [border("\u250c", "\u252c", "\u2510", base + i)]
    for k, row in enumerate(parsed):
        src = base + data[k][1]
        columns = [[r[0] for r in wrapped(c, w)] for c, w in zip(row, widths)]
        for sub in range(max(len(c) for c in columns)):
            out = cells("\u2502", src, frozenset({"dim"}))
            for col, w, align in zip(columns, widths, aligns):
                piece = col[sub] if sub < len(col) else []
                pad = max(w - sum(utility.char_width(c[0]) for c in piece), 0)
                left_pad = pad if align == "r" else pad // 2 if align == "c" else 0
                out += cells(" " * (left_pad + 1), src) + piece
                out += cells(" " * (pad - left_pad + 1), src)
                out += cells("\u2502", src, frozenset({"dim"}))
            rows.append((out, src))
        if k == 0:
            rows.append(border("\u251c", "\u253c", "\u2524", base + i + 1))
    rows.append(border("\u2514", "\u2534", "\u2518", base + j - 1))
    return rows, j


def render_markdown(lines, width, base=0, depth=0):
    """Main markdown rendering function."""
    rows, i, n = [], 0, len(lines)
    width = max(width, 4)
    list_indents = []

    def blank(src):
        if rows and rows[-1][0]:
            rows.append(([], src))

    while i < n:
        line = lines[i].expandtabs(config.TAB)
        src = base + i
        if not line.strip():
            blank(src)
            i += 1
            continue

        fence = FENCE.match(line)
        indented = line.startswith("    ") and not list_indents and (
            i == 0 or not lines[i - 1].strip() or (rows and "codeblock" in
            (rows[-1][0][0][1] if rows[-1][0] else ())))
        if fence or indented:
            blank(src)
            style = frozenset({"codeblock"})
            body = []
            if fence:
                mark = fence.group(1)
                end = re.compile(r"^ {0,3}%s{%d,}\s*$" % (re.escape(mark[0]), len(mark)))
                if fence.group(2).strip():
                    label = utility.clip(" " + fence.group(2).strip(), width)
                    rows.append((cells(label, src, frozenset({"dim"})), src))
                i += 1
                while i < n and not end.match(lines[i]):
                    body.append((lines[i].expandtabs(config.TAB), base + i))
                    i += 1
                i += 1
            else:
                while i < n and lines[i].expandtabs(config.TAB).startswith("    "):
                    body.append((lines[i].expandtabs(config.TAB)[4:], base + i))
                    i += 1
            for text, s in body:
                for a, b in utility.wrap_spans(text, width - 2):
                    piece = " " + text[a:b]
                    piece += " " * max(width - utility.text_width(piece), 0)
                    rows.append((cells(piece, s, style), s))
            blank(base + min(i, n - 1))
            continue

        if line.lstrip().startswith("<!--"):
            while i < n and "-->" not in lines[i]:
                i += 1
            i += 1
            continue

        heading = HEADING.match(line)
        setext = (i + 1 < n and re.match(r"^ {0,3}(=+|-+)\s*$", lines[i + 1])
                and not starts_block(lines, i))
        if heading or setext:
            list_indents = []
            if heading:
                level, text, used = len(heading.group(1)), heading.group(2) or "", 1
            else:
                level = 1 if lines[i + 1].strip()[0] == "=" else 2
                text, used = line.strip(), 2
            blank(src)
            style = frozenset({"h%d" % min(level, 4)})
            prefix = cells("" if level < 3 else "#" * level + " ", src, style)
            part = wrapped(inline(text, src, style), width, prefix, ())
            rows += part
            if level <= 2:
                size = min(width, max(sum(utility.char_width(c[0]) for c in r[0]) for r in part))
                ch = "\u2550" if level == 1 else "\u2500"
                rows.append((cells(ch * max(size, 1), src, style), src))
            i += used
            blank(base + min(i, n - 1))
            continue

        if RULE.match(line):
            list_indents = []
            rows.append((cells("\u2500" * width, src, frozenset({"dim"})), src))
            i += 1
            continue

        if QUOTE.match(line) and depth < 6:
            list_indents = []
            block = []
            while i < n and lines[i].strip() and (
                    QUOTE.match(lines[i]) or (block and not starts_block(lines, i))):
                block.append(QUOTE.sub("", lines[i], count=1))
                i += 1
            bar = cells("\u258e ", src, frozenset({"quote"}))
            for content, s in render_markdown(block, width - 2, src, depth + 1):
                rows.append(([(bar[0][0], bar[0][1], s), (" ", bar[0][1], s)] + content, s))
            continue

        if is_table(lines, i):
            list_indents = []
            part, i = render_table(lines, i, base, width)
            rows += part
            continue

        item = ITEM.match(line)
        if item:
            indent = len(item.group(1))
            while list_indents and indent < list_indents[-1]:
                list_indents.pop()
            if not list_indents or indent > list_indents[-1]:
                list_indents.append(indent)
            level = len(list_indents) - 1
            marker, text = item.group(2), item.group(3) or ""
            task = re.match(r"^\[([ xX])\](?:\s+|$)", text)
            if task:
                marker = "\u2610" if task.group(1) == " " else "\u2611"
                text = text[task.end():]
            elif marker in "-*+":
                marker = "\u2022\u25e6\u25aa"[level % 3]
            pad = min(level * 2, width // 2)
            first = cells(" " * pad + marker + " ", src, frozenset({"marker"}))
            rest = cells(" " * len(first), src)
            content = inline(text.strip(), src)
            i += 1
            while i < n and not starts_block(lines, i):
                content += cells(" ", base + i) + inline(lines[i].strip(), base + i)
                i += 1
            rows += wrapped(content, width, first, rest)
            continue

        # paragraph
        lead = cells(" " * (len(list_indents) * 2), src) if line[0] == " " else []
        if line[0] != " ":
            list_indents = []
        content = []
        while True:
            raw = lines[i]
            hard = raw.endswith("  ") or raw.endswith("\\")
            text = raw.strip()
            if raw.endswith("\\"):
                text = text[:-1]
            content += inline(text, base + i)
            i += 1
            if i >= n or starts_block(lines, i) or re.match(r"^ {0,3}=+\s*$", lines[i]):
                break
            content += cells("\n" if hard else " ", base + i - 1)
        rows += wrapped(content, width, lead, lead)

    return rows
