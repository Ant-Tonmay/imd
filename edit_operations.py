"""Edit operations for imd - yank, delete, paste, operate.

Handles text manipulation operations.
"""


class EditOperations:
    """Manages text editing operations."""
    
    def __init__(self, editor):
        self.editor = editor
    
    def yank_delete(self, start, end, linewise, delete, change=False):
        """Yank (copy) and optionally delete text."""
        ed = self.editor
        (y1, x1), (y2, x2) = start, end
        
        if linewise:
            ed.register = ("\n".join(ed.lines[y1:y2 + 1]), True)
            if delete:
                ed.lines[y1:y2 + 1] = [""] if change else []
                ed.lines = ed.lines or [""]
                ed.cy = min(y1, len(ed.lines) - 1)
                ed.cx = 0 if change else ed.first_nonblank(ed.cy)
        else:
            if y1 == y2:
                text = ed.lines[y1][x1:x2]
            else:
                text = "\n".join([ed.lines[y1][x1:]] + ed.lines[y1 + 1:y2]
                                 + [ed.lines[y2][:x2]])
            ed.register = (text, False)
            if delete:
                ed.lines[y1:y2 + 1] = [ed.lines[y1][:x1] + ed.lines[y2][x2:]]
            ed.cy, ed.cx = y1, x1
    
    def operate(self, op, target, key):
        """Perform an operator on a motion target."""
        ed = self.editor
        ty, tx, how = target
        start, end = (ed.cy, ed.cx), (ty, tx)
        
        if op != "y":
            ed.snapshot()
        
        if how == "line":
            a, b = sorted((ed.cy, ty))
            self.yank_delete((a, 0), (b, 0), True, op != "y", op == "c")
        else:
            if end < start:
                start, end = end, start
            elif how == "incl":
                end = (end[0], min(end[1] + 1, len(ed.lines[end[0]])))
            elif key == "w" and end[0] > start[0]:
                end = (start[0], len(ed.lines[start[0]]))
            self.yank_delete(start, end, False, op != "y")
        
        if op == "c":
            ed.mode = "INSERT"
        elif op == "y":
            ed.message = "yanked"
    
    def paste(self, after, count):
        """Paste yanked/deleted text."""
        ed = self.editor
        text, linewise = ed.register
        
        if not text and not linewise:
            return
        
        ed.snapshot()
        
        if linewise:
            at = ed.cy + 1 if after else ed.cy
            ed.lines[at:at] = text.split("\n") * count
            ed.cy, ed.cx = at, ed.first_nonblank(at)
        else:
            line = ed.lines[ed.cy]
            x = min(ed.cx + 1, len(line)) if after else ed.cx
            parts = (line[:x] + text * count + line[x:]).split("\n")
            ed.lines[ed.cy:ed.cy + 1] = parts
            if len(parts) == 1:
                ed.cx = x + len(text) * count - 1
            else:
                ed.cx = x
