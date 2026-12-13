import re
import functools
import config
import unicodedata
def kind_of(ch):
    if ch.isspace():
        return 0
    return 1 if ch.isalnum() or ch == "_" else 2


def parse_split(arg, current):
    """Return the editor percentage for '30:70', '30', '+10' or '-10'."""
    arg = arg.strip()
    if re.fullmatch(r"[+-]\d+", arg):
        return min(100, max(0, current + int(arg)))
    m = re.fullmatch(r"(\d+)\s*[:/]\s*(\d+)", arg)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if a + b == 0:
            raise ValueError("both sides cannot be 0")
        return round(100 * a / (a + b))
    if re.fullmatch(r"\d+", arg) and int(arg) <= 100:
        return int(arg)
    raise ValueError("use :split 30:70, :split 30, :split +10 or :split -10")


def char_width(ch):
    if unicodedata.combining(ch) or ch in "\u200b\u200c\u200d\ufe0e\ufe0f":
        return 0
    return 2 if unicodedata.east_asian_width(ch) in "WF" else 1


def printable(ch):
    """Never send raw control characters from a file to the terminal."""
    return "\u00b7" if unicodedata.category(ch) in ("Cc", "Cs") else ch


def text_width(text):
    return sum(char_width(c) for c in text)


def clip(text, width):
    out, used = [], 0
    for ch in text:
        w = char_width(ch)
        if used + w > width:
            break
        out.append(printable(ch))
        used += w
    return "".join(out)


def wrap_spans(chars, width):
    """Split a sequence of characters into (start, end) rows of <= width cells."""
    width = max(width, 2)
    spans, start, used, space, i = [], 0, 0, -1, 0
    while i < len(chars):
        ch = chars[i]
        w = config.TAB if ch == "\t" else char_width(ch)
        if used + w > width and i > start:
            cut = space + 1 if space >= start else i
            spans.append((start, cut))
            start, used, space, i = cut, 0, -1, cut
            continue
        used += w
        if ch in " \t":
            space = i
        i += 1
    spans.append((start, len(chars)))
    return spans


@functools.lru_cache(maxsize=50000)
def wrap_line(line, width):
    return tuple(wrap_spans(line, width))
