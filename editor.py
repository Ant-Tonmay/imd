import re
import os
import tempfile
import utility
import config
from history_manager import HistoryManager
from cursor_manager import CursorManager
from command_runner import CommandRunner
from edit_operations import EditOperations


class Editor:
    def __init__(self, path=None, split=50, numbers=True):
        self.split = split
        self.numbers = numbers
        self.register = ("", False)
        self.search = ""
        self.message = "type :help for help"
        self.running = True
        self.recovered = None
        self.help = False
        self.help_top = 0
        self.preview_top = 0
        self.page = 20
        self.history = HistoryManager()
        self.cursor = CursorManager(self)
        self.command_runner = CommandRunner(self)
        self.edit_ops = EditOperations(self)
        self.load(path)

    # ---- files
    def load(self, path):
        lines, newline, final, mtime = [""], "\n", True, None
        self.bom = ""
        if path:
            path = os.path.expanduser(path)
            if os.path.exists(path):
                with open(path, "rb") as f:
                    data = f.read().decode("utf-8")
                mtime = os.stat(path).st_mtime_ns
                if data.startswith("\ufeff"):
                    self.bom, data = "\ufeff", data[1:]
                newline = "\r\n" if "\r\n" in data else "\n"
                final = data.endswith("\n") or not data
                if data:
                    lines = data.replace("\r\n", "\n").split("\n")
                    if final:
                        lines.pop()
        self.path, self.lines, self.newline = path, lines, newline
        self.final_newline, self.mtime = final, mtime
        self.saved = list(lines)
        self.cy = self.cx = self.want = 0
        self.mode = "NORMAL"
        self.undo, self.redo = [], []  # Keep for compatibility
        self.reset_pending()
        self.cmd = ""
        self.anchor = (0, 0)
        self.preview_top = 0

    @property
    def modified(self):
        return self.lines != self.saved

    def data(self):
        text = self.newline.join(self.lines)
        if self.final_newline and self.lines != [""]:
            text += self.newline
        return (self.bom + text).encode("utf-8")

    def save(self, name=None, force=False):
        target = os.path.expanduser(name) if name else self.path
        if not target:
            self.message = "no file name - use :w name.md"
            return False
        same = self.path and os.path.realpath(target) == os.path.realpath(self.path)
        real = os.path.realpath(target)
        if not force and os.path.exists(real):
            if not same:
                self.message = "file exists (add ! to overwrite)"
                return False
            if os.stat(real).st_mtime_ns != self.mtime:
                self.message = "file changed on disk (:w! to overwrite, :e! to reload)"
                return False
        tmp = None
        try:
            if os.path.exists(real):
                mode = os.stat(real).st_mode & 0o7777
            else:
                mask = os.umask(0)
                os.umask(mask)
                mode = 0o666 & ~mask
            fd, tmp = tempfile.mkstemp(prefix=".mdsplit-", dir=os.path.dirname(real) or ".")
            with os.fdopen(fd, "wb") as f:
                f.write(self.data())
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp, mode)
            os.replace(tmp, real)
        except (OSError, UnicodeError) as e:
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
            self.message = "save failed: %s" % e
            return False
        if same or not self.path:
            self.path = target
            self.saved = list(self.lines)
            self.mtime = os.stat(real).st_mtime_ns
        self.message = '"%s" %d lines written' % (target, len(self.lines))
        return True

    # ---- undo
    def snapshot(self):
        self.history.snapshot(self.lines, self.cy, self.cx)
        # Keep undo list for backward compatibility
        self.undo.append((list(self.lines), self.cy, self.cx))
        del self.undo[:-500]
        self.redo = []

    def history(self, source, dest, label):
        """Delegate to history manager."""
        if source is self.undo:
            state = self.history.undo(self.lines, self.cy, self.cx)
        else:
            state = self.history.redo(self.lines, self.cy, self.cx)
        
        if state is None:
            self.message = "already at %s change" % label
            return
        
        self.lines, self.cy, self.cx = state
        # Update compatibility lists
        if source is self.undo and self.undo:
            dest.append(self.undo.pop())
        elif source is self.redo and self.redo:
            dest.append(self.redo.pop())

    # ---- cursor helpers
    def clamp(self):
        self.cursor.clamp()

    def first_nonblank(self, y):
        return self.cursor.first_nonblank(y)

    def next_pos(self, y, x):
        return self.cursor.next_pos(y, x)

    def prev_pos(self, y, x):
        return self.cursor.prev_pos(y, x)

    def kind_at(self, y, x):
        return self.cursor.kind_at(y, x)

    def word_forward(self, y, x):
        return self.cursor.word_forward(y, x)

    def word_end(self, y, x):
        return self.cursor.word_end(y, x)

    def word_back(self, y, x):
        return self.cursor.word_back(y, x)

    # ---- motions: returns (y, x, type) or None
    def motion(self, key, count):
        return self.cursor.motion(key, count)

    # ---- ranges
    def yank_delete(self, start, end, linewise, delete, change=False):
        """Delegate to EditOperations."""
        self.edit_ops.yank_delete(start, end, linewise, delete, change)

    def operate(self, op, target, key):
        """Delegate to EditOperations."""
        self.edit_ops.operate(op, target, key)

    def paste(self, after, count):
        """Delegate to EditOperations."""
        self.edit_ops.paste(after, count)

    def find(self, backwards=False):
        """Search for text pattern."""
        if not self.search:
            self.message = "no search pattern"
            return
        try:
            rx = re.compile(self.search)
        except re.error:
            rx = re.compile(re.escape(self.search))
        hits = [(y, m.start()) for y, line in enumerate(self.lines)
                for m in rx.finditer(line)]
        if not hits:
            self.message = "not found: %s" % self.search
            return
        here = (self.cy, self.cx)
        if backwards:
            self.cy, self.cx = next((h for h in reversed(hits) if h < here), hits[-1])
        else:
            self.cy, self.cx = next((h for h in hits if h > here), hits[0])
        self.want = self.cx
        self.message = "/%s  (%d matches)" % (self.search, len(hits))

    # ---- key handling
    def reset_pending(self):
        self.count = ""
        self.op = None
        self.op_count = 0
        self.prefix = ""

    def key(self, k):
        """Key handling delegated to KeyHandler in imd.py."""
        # This method kept for interface compatibility
        # Actual handling done by key_handler.KeyHandler
        pass
    
    def selection(self):
        """(start, end_exclusive, linewise) of the visual selection."""
        a, b = sorted((self.anchor, (self.cy, self.cx)))
        if self.mode == "V-LINE":
            return (a[0], 0), (b[0], len(self.lines[b[0]])), True
        return a, (b[0], min(b[1] + 1, len(self.lines[b[0]]))), False

    def run(self, text):
        """Delegate command execution to CommandRunner."""
        self.command_runner.run(text)

    def substitute(self, scope, sep, body):
        """Delegate substitution to CommandRunner."""
        self.command_runner.substitute(scope, sep, body)

