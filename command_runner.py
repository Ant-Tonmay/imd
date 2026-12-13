"""Command execution for imd editor commands.

Handles :w, :q, :e, :split, substitution, etc.
"""
import re
import utility


class CommandRunner:
    """Executes editor commands."""
    
    def __init__(self, editor):
        self.editor = editor
    
    def run(self, text):
        """Execute a command line."""
        ed = self.editor
        ed.message = ""
        if not text:
            return
        
        if text.isdigit():
            ed.cy = min(max(int(text) - 1, 0), len(ed.lines) - 1)
            ed.cx = ed.want = ed.first_nonblank(ed.cy)
            return
        
        sub = re.match(r"^(%?)s([/#|])(.*)$", text)
        if sub:
            self.substitute(sub.group(1), sub.group(2), sub.group(3))
            return
        
        name, _, arg = text.partition(" ")
        arg = arg.strip()
        force = name.endswith("!")
        name = name.rstrip("!")
        
        if name in ("q", "quit"):
            self._quit(force)
        elif name in ("w", "write"):
            ed.save(arg or None, force)
        elif name in ("wq", "x", "xit"):
            self._write_quit(name, arg, force)
        elif name in ("e", "edit"):
            self._edit(arg, force)
        elif name in ("split", "sp", "vsplit", "vs"):
            self._split(arg)
        elif name == "set" and arg in ("nu", "number", "nonu", "nonumber"):
            ed.numbers = not arg.startswith("no")
        elif name in ("help", "h"):
            ed.help, ed.help_top = True, 0
        else:
            ed.message = "not a command: %s" % text
    
    def _quit(self, force):
        """Handle quit command."""
        ed = self.editor
        if ed.modified and not force:
            ed.message = "unsaved changes (:wq to save, :q! to discard)"
        else:
            ed.running = False
    
    def _write_quit(self, name, arg, force):
        """Handle write-quit commands."""
        ed = self.editor
        if name != "wq" and not arg and not ed.modified:
            ed.running = False
        elif ed.save(arg or None, force):
            if ed.modified:
                ed.message = "wrote a copy; this buffer is still unsaved"
            else:
                ed.running = False
    
    def _edit(self, arg, force):
        """Handle edit command."""
        ed = self.editor
        if ed.modified and not force:
            ed.message = "unsaved changes (:e! to discard)"
        elif not (arg or ed.path):
            ed.message = "no file name"
        else:
            try:
                ed.load(arg or ed.path)
            except (OSError, UnicodeError) as e:
                ed.message = "cannot open: %s" % e
    
    def _split(self, arg):
        """Handle split command."""
        ed = self.editor
        if not arg:
            ed.message = "split is %d:%d" % (ed.split, 100 - ed.split)
            return
        try:
            ed.split = utility.parse_split(arg, ed.split)
            ed.message = "split %d:%d" % (ed.split, 100 - ed.split)
        except ValueError as e:
            ed.message = str(e)
    
    def substitute(self, scope, sep, body):
        """Perform substitution."""
        ed = self.editor
        parts = re.split(r"(?<!\\)" + re.escape(sep), body)
        if len(parts) < 2 or not parts[0]:
            ed.message = "usage: :%s/old/new/g"
            return
        old, new = (p.replace("\\" + sep, sep) for p in parts[:2])
        flags = parts[2] if len(parts) > 2 else ""
        rows = range(len(ed.lines)) if scope else [ed.cy]
        total, result = 0, list(ed.lines)
        try:
            rx = re.compile(old, re.I if "i" in flags else 0)
            for y in rows:
                result[y], count = rx.subn(new, result[y], 0 if "g" in flags else 1)
                total += count
        except (re.error, IndexError) as e:
            ed.message = "bad pattern: %s" % e
            return
        if total:
            ed.snapshot()
            ed.lines = "\n".join(result).split("\n")
        ed.message = "%d replacement(s)" % total
