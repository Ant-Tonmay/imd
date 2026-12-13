"""Cursor and motion management for imd.

Handles cursor positioning, word navigation, and motion commands.
"""
import utility


class CursorManager:
    """Manages cursor position and movements."""
    
    def __init__(self, editor):
        self.editor = editor
    
    def clamp(self):
        """Clamp cursor to valid position."""
        ed = self.editor
        ed.cy = min(max(ed.cy, 0), len(ed.lines) - 1)
        end = len(ed.lines[ed.cy])
        if ed.mode not in ("INSERT",):
            end = max(end - 1, 0)
        ed.cx = min(max(ed.cx, 0), end)
    
    def first_nonblank(self, y):
        """Get first non-whitespace character position."""
        line = self.editor.lines[y]
        return len(line) - len(line.lstrip())
    
    def next_pos(self, y, x):
        """Get next character position."""
        lines = self.editor.lines
        if x < len(lines[y]):
            return y, x + 1
        return (y + 1, 0) if y + 1 < len(lines) else (y, x)
    
    def prev_pos(self, y, x):
        """Get previous character position."""
        lines = self.editor.lines
        if x > 0:
            return y, x - 1
        return (y - 1, len(lines[y - 1])) if y > 0 else (y, x)
    
    def kind_at(self, y, x):
        """Get character kind at position (word, space, punctuation)."""
        lines = self.editor.lines
        return utility.kind_of(lines[y][x]) if x < len(lines[y]) else 0
    
    def word_forward(self, y, x):
        """Move to start of next word."""
        lines = self.editor.lines
        start = self.kind_at(y, x)
        if start:
            while x < len(lines[y]) and self.kind_at(y, x) == start:
                x += 1
        while True:
            if x < len(lines[y]):
                if self.kind_at(y, x):
                    return y, x
                x += 1
            elif y + 1 < len(lines):
                y, x = y + 1, 0
                if not lines[y]:
                    return y, 0
            else:
                return y, x
    
    def word_end(self, y, x):
        """Move to end of current/next word."""
        pos = self.next_pos(y, x)
        while self.kind_at(*pos) == 0 and self.next_pos(*pos) != pos:
            pos = self.next_pos(*pos)
        y, x = pos
        k = self.kind_at(y, x)
        while x + 1 < len(self.editor.lines[y]) and self.kind_at(y, x + 1) == k:
            x += 1
        return y, x
    
    def word_back(self, y, x):
        """Move to start of current/previous word."""
        pos = self.prev_pos(y, x)
        while self.kind_at(*pos) == 0 and self.editor.lines[pos[0]] and pos != (0, 0):
            pos = self.prev_pos(*pos)
        y, x = pos
        k = self.kind_at(y, x)
        while x > 0 and self.kind_at(y, x - 1) == k:
            x -= 1
        return y, x
    
    def motion(self, key, count):
        """Execute motion command and return (y, x, type) or None."""
        ed = self.editor
        n = count or 1
        y, x = ed.cy, ed.cx
        last = len(ed.lines) - 1
        
        if key in ("h", "LEFT", "BS"):
            return y, max(x - n, 0), "excl"
        if key in ("l", "RIGHT", " "):
            return y, min(x + n, len(ed.lines[y])), "excl"
        if key in ("j", "DOWN", "ENTER", "k", "UP", "C-d", "C-u", "PGDN", "PGUP"):
            step = {"C-d": ed.page // 2, "C-u": -(ed.page // 2),
                    "PGDN": ed.page, "PGUP": -ed.page,
                    "k": -1, "UP": -1}.get(key, 1)
            ny = min(max(y + step * n, 0), last)
            return ny, ed.want, "line"
        if key in ("0", "HOME"):
            return y, 0, "excl"
        if key == "^":
            return y, self.first_nonblank(y), "excl"
        if key in ("$", "END"):
            y = min(y + n - 1, last)
            return y, max(len(ed.lines[y]) - 1, 0), "incl"
        if key in ("G", "gg"):
            ny = min(count - 1, last) if count else (last if key == "G" else 0)
            return ny, self.first_nonblank(ny), "line"
        if key in ("w", "b", "e"):
            step = {"w": self.word_forward, "b": self.word_back, "e": self.word_end}[key]
            for _ in range(n):
                y, x = step(y, x)
            return y, x, "incl" if key == "e" else "excl"
        return None
