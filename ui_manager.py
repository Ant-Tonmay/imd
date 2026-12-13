"""UI Manager for imd - handles terminal display using curses.

Implements Strategy pattern for different rendering strategies.
"""
import curses
import utility
import config


def pane_widths(total, split):
    """Columns for (editor, preview); one column goes to the divider."""
    if split >= 100:
        return total, 0
    if split <= 0:
        return 0, total
    usable = total - 1
    left = round(usable * split / 100)
    left = max(min(left, usable - config.MIN_PANE), min(config.MIN_PANE, usable // 2))
    return left, usable - left


class DisplayStrategy:
    """Base strategy for different display modes."""
    
    def draw(self, ui, width, body):
        raise NotImplementedError


class EditorDisplayStrategy(DisplayStrategy):
    """Strategy for drawing the editor pane."""
    
    def draw(self, ui, width, body):
        ed = ui.ed
        gutter = len(str(len(ed.lines))) + 1 if ed.numbers else 0
        if gutter >= width - 4:
            gutter = 0
        room = max(width - gutter - 1, 2)
        rows, cur_row, cur_col = [], 0, 0
        
        for y, line in enumerate(ed.lines):
            spans = utility.wrap_line(line, room)
            for n, (a, b) in enumerate(spans):
                if y == ed.cy and a <= ed.cx and (ed.cx < b or n == len(spans) - 1):
                    cur_row = len(rows)
                    cur_col = utility.text_width(line[a:ed.cx].expandtabs(config.TAB))
                    if cur_col >= room:
                        cur_row, cur_col = cur_row + 1, 0
                        rows.append((y, a, b, n == 0))
                        rows.append((y, b, b, False))
                        continue
                rows.append((y, a, b, n == 0))
        
        if cur_row < ui.top:
            ui.top = cur_row
        elif cur_row >= ui.top + body:
            ui.top = cur_row - body + 1
        ui.top = max(min(ui.top, len(rows) - 1), 0)

        selected = None
        if ed.mode in ("VISUAL", "V-LINE"):
            selected = ed.selection()
        
        for sy, (y, a, b, first) in enumerate(rows[ui.top:ui.top + body]):
            if gutter and first:
                ui.put(sy, 0, "%*d " % (gutter - 1, y + 1), curses.A_DIM)
            line, col = ed.lines[y], 0
            base = curses.A_NORMAL
            
            # Apply heading style if line is heading
            import re
            HEADING = re.compile(r"^ {0,3}(#{1,6})(?:\s+(.*?))?(?:\s+#+)?\s*$")
            if HEADING.match(line):
                base = ui.attrs["h1"]
            
            for x in range(a, b):
                ch = line[x]
                shown = " " * config.TAB if ch == "\t" else utility.printable(ch)
                attr = base
                if selected:
                    s, e, linewise = selected
                    if (s[0] <= y <= e[0]) if linewise else (s <= (y, x) < e):
                        attr |= curses.A_REVERSE
                if col + utility.text_width(shown) > room:
                    break
                ui.put(sy, gutter + col, shown, attr)
                col += utility.text_width(shown)
        
        ratio = (cur_row - ui.top) / max(body - 1, 1)
        return (cur_row - ui.top, gutter + cur_col), ratio


class PreviewDisplayStrategy(DisplayStrategy):
    """Strategy for drawing the preview pane."""
    
    def draw(self, ui, x, width, body, ratio, follow, render_func):
        ed = ui.ed
        inner = max(width - 2, 4)
        key, cached_width, rows = ui.cache
        
        if key != ed.lines or cached_width != inner:
            rows = render_func(ed.lines, inner)
            ui.cache = (list(ed.lines), inner, rows)
        
        if follow:
            target = 0
            for i, (_, src) in enumerate(rows):
                if src <= ed.cy:
                    if src != (rows[target][1] if rows else -1):
                        target = i
                else:
                    break
            ed.preview_top = target - int(ratio * (body - 1))
        
        ed.preview_top = max(min(ed.preview_top, len(rows) - body), 0)
        if follow and rows:
            ed.preview_top = max(ed.preview_top, target - body + 1)
        
        self._draw_rows(ui, rows, ed.preview_top, x + 1, inner, body)
    
    def _draw_rows(self, ui, rows, top, x, width, body):
        for sy, (content, _) in enumerate(rows[top:top + body]):
            col, run, style = 0, "", None
            start = 0
            for ch, styles, _src in content:
                w = utility.char_width(ch)
                if col + w > width:
                    break
                if styles != style:
                    if run:
                        ui.put(sy, x + start, run, ui.attr(style))
                    run, style, start = "", styles, col
                run += utility.printable(ch)
                col += w
            if run:
                ui.put(sy, x + start, run, ui.attr(style))


class UI:
    """Main UI class managing the terminal display."""
    
    def __init__(self, screen, editor):
        self.screen, self.ed = screen, editor
        self.top = 0
        self.cache = (None, None, [])
        self.attrs = self.make_styles()
        self.editor_strategy = EditorDisplayStrategy()
        self.preview_strategy = PreviewDisplayStrategy()

    def make_styles(self):
        """Create color and style attributes."""
        colors = {}
        if curses.has_colors():
            curses.start_color()
            try:
                curses.use_default_colors()
                back = -1
            except curses.error:
                back = curses.COLOR_BLACK
            names = ("CYAN", "GREEN", "YELLOW", "MAGENTA", "BLUE")
            for i, name in enumerate(names, 1):
                curses.init_pair(i, getattr(curses, "COLOR_" + name), back)
                colors[name] = curses.color_pair(i)
        c = colors.get
        italic = getattr(curses, "A_ITALIC", curses.A_UNDERLINE)
        return {
            "h1": c("CYAN", 0) | curses.A_BOLD, "h2": c("GREEN", 0) | curses.A_BOLD,
            "h3": c("YELLOW", 0) | curses.A_BOLD, "h4": c("MAGENTA", 0) | curses.A_BOLD,
            "bold": curses.A_BOLD, "italic": italic, "strike": curses.A_DIM,
            "code": c("YELLOW", curses.A_BOLD), "codeblock": c("GREEN", curses.A_BOLD),
            "link": c("BLUE", 0) | curses.A_UNDERLINE, "dim": curses.A_DIM,
            "quote": c("MAGENTA", 0), "marker": c("CYAN", 0) | curses.A_BOLD,
        }

    def put(self, y, x, text, attr=0):
        """Safely write text to screen at position."""
        try:
            self.screen.addstr(y, x, text, attr)
        except curses.error:
            pass

    def draw(self, render_func):
        """Main draw method coordinating all display elements."""
        ed = self.ed
        self.screen.erase()
        height, width = self.screen.getmaxyx()
        
        if height < 4 or width < 20:
            self.put(0, 0, utility.clip("window too small", width - 1))
            self.screen.refresh()
            return
        
        body = height - 2
        ed.page = body
        cursor = None
        
        if ed.help:
            rows = render_func(config.HELP.split("\n"), width - 2)
            ed.help_top = max(min(ed.help_top, len(rows) - body), 0)
            self.preview_strategy._draw_rows(self, rows, ed.help_top, 1, width - 2, body)
        else:
            left, right = pane_widths(width, ed.split)
            ratio = 0.0
            if left:
                cursor, ratio = self.editor_strategy.draw(self, left, body)
            if right:
                x = left + 1 if left else 0
                if left:
                    for y in range(body):
                        self.put(y, left, "\u2502", curses.A_DIM)
                self.preview_strategy.draw(self, x, right, body, ratio, bool(left), render_func)
        
        self.draw_status(height, width)
        
        if ed.mode == "COMMAND":
            shown = ed.cmd
            while utility.text_width(shown) > width - 2:
                shown = shown[1:]
            cursor = (height - 1, utility.text_width(shown))
            self.put(height - 1, 0, utility.clip(shown, width - 1))
        else:
            self.put(height - 1, 0, utility.clip(ed.message, width - 1))
        
        try:
            curses.curs_set(0 if cursor is None else 1)
        except curses.error:
            pass
        if cursor:
            self.screen.move(*cursor)
        self.screen.refresh()

    def attr(self, styles):
        """Combine multiple style attributes."""
        value = 0
        for name in sorted(styles):
            value |= self.attrs.get(name, 0)
        return value

    def draw_status(self, height, width):
        """Draw the status line at the bottom."""
        ed = self.ed
        mode = "HELP" if ed.help else ed.mode
        name = ed.path or "[no name]"
        left = " %s  %s%s" % (mode, name, " [+]" if ed.modified else "")
        right = "%d:%d  split %d:%d " % (ed.cy + 1, ed.cx + 1, ed.split, 100 - ed.split)
        left = utility.clip(left, max(width - len(right) - 1, 0))
        line = left + " " * max(width - utility.text_width(left) - len(right), 0) + right
        self.put(height - 2, 0, utility.clip(line, width), curses.A_REVERSE)
