import re
import os
import tempfile
import utility
import config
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
        self.undo, self.redo = [], []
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
        self.undo.append((list(self.lines), self.cy, self.cx))
        del self.undo[:-500]
        self.redo = []

    def history(self, source, dest, label):
        if not source:
            self.message = "already at %s change" % label
            return
        dest.append((list(self.lines), self.cy, self.cx))
        self.lines, self.cy, self.cx = source.pop()

    # ---- cursor helpers
    def clamp(self):
        self.cy = min(max(self.cy, 0), len(self.lines) - 1)
        end = len(self.lines[self.cy])
        if self.mode not in ("INSERT",):
            end = max(end - 1, 0)
        self.cx = min(max(self.cx, 0), end)

    def first_nonblank(self, y):
        line = self.lines[y]
        return len(line) - len(line.lstrip())

    def next_pos(self, y, x):
        if x < len(self.lines[y]):
            return y, x + 1
        return (y + 1, 0) if y + 1 < len(self.lines) else (y, x)

    def prev_pos(self, y, x):
        if x > 0:
            return y, x - 1
        return (y - 1, len(self.lines[y - 1])) if y > 0 else (y, x)

    def kind_at(self, y, x):
        return utility.kind_of(self.lines[y][x]) if x < len(self.lines[y]) else 0

    def word_forward(self, y, x):
        start = self.kind_at(y, x)
        if start:
            while x < len(self.lines[y]) and self.kind_at(y, x) == start:
                x += 1
        while True:
            if x < len(self.lines[y]):
                if self.kind_at(y, x):
                    return y, x
                x += 1
            elif y + 1 < len(self.lines):
                y, x = y + 1, 0
                if not self.lines[y]:
                    return y, 0
            else:
                return y, x

    def word_end(self, y, x):
        pos = self.next_pos(y, x)
        while self.kind_at(*pos) == 0 and self.next_pos(*pos) != pos:
            pos = self.next_pos(*pos)
        y, x = pos
        k = self.kind_at(y, x)
        while x + 1 < len(self.lines[y]) and self.kind_at(y, x + 1) == k:
            x += 1
        return y, x

    def word_back(self, y, x):
        pos = self.prev_pos(y, x)
        while self.kind_at(*pos) == 0 and self.lines[pos[0]] and pos != (0, 0):
            pos = self.prev_pos(*pos)
        y, x = pos
        k = self.kind_at(y, x)
        while x > 0 and self.kind_at(y, x - 1) == k:
            x -= 1
        return y, x

    # ---- motions: returns (y, x, type) or None
    def motion(self, key, count):
        n = count or 1
        y, x = self.cy, self.cx
        last = len(self.lines) - 1
        if key in ("h", "LEFT", "BS"):
            return y, max(x - n, 0), "excl"
        if key in ("l", "RIGHT", " "):
            return y, min(x + n, len(self.lines[y])), "excl"
        if key in ("j", "DOWN", "ENTER", "k", "UP", "C-d", "C-u", "PGDN", "PGUP"):
            step = {"C-d": self.page // 2, "C-u": -(self.page // 2),
                    "PGDN": self.page, "PGUP": -self.page,
                    "k": -1, "UP": -1}.get(key, 1)
            ny = min(max(y + step * n, 0), last)
            return ny, self.want, "line"
        if key in ("0", "HOME"):
            return y, 0, "excl"
        if key == "^":
            return y, self.first_nonblank(y), "excl"
        if key in ("$", "END"):
            y = min(y + n - 1, last)
            return y, max(len(self.lines[y]) - 1, 0), "incl"
        if key in ("G", "gg"):
            ny = min(count - 1, last) if count else (last if key == "G" else 0)
            return ny, self.first_nonblank(ny), "line"
        if key in ("w", "b", "e"):
            step = {"w": self.word_forward, "b": self.word_back, "e": self.word_end}[key]
            for _ in range(n):
                y, x = step(y, x)
            return y, x, "incl" if key == "e" else "excl"
        return None

    # ---- ranges
    def yank_delete(self, start, end, linewise, delete, change=False):
        """start/end are (y, x); end is exclusive for character ranges."""
        (y1, x1), (y2, x2) = start, end
        if linewise:
            self.register = ("\n".join(self.lines[y1:y2 + 1]), True)
            if delete:
                self.lines[y1:y2 + 1] = [""] if change else []
                self.lines = self.lines or [""]
                self.cy = min(y1, len(self.lines) - 1)
                self.cx = 0 if change else self.first_nonblank(self.cy)
        else:
            if y1 == y2:
                text = self.lines[y1][x1:x2]
            else:
                text = "\n".join([self.lines[y1][x1:]] + self.lines[y1 + 1:y2]
                                 + [self.lines[y2][:x2]])
            self.register = (text, False)
            if delete:
                self.lines[y1:y2 + 1] = [self.lines[y1][:x1] + self.lines[y2][x2:]]
            self.cy, self.cx = y1, x1

    def operate(self, op, target, key):
        ty, tx, how = target
        start, end = (self.cy, self.cx), (ty, tx)
        if op != "y":
            self.snapshot()
        if how == "line":
            a, b = sorted((self.cy, ty))
            self.yank_delete((a, 0), (b, 0), True, op != "y", op == "c")
        else:
            if end < start:
                start, end = end, start
            elif how == "incl":
                end = (end[0], min(end[1] + 1, len(self.lines[end[0]])))
            elif key == "w" and end[0] > start[0]:
                end = (start[0], len(self.lines[start[0]]))
            self.yank_delete(start, end, False, op != "y")
        if op == "c":
            self.mode = "INSERT"
        elif op == "y":
            self.message = "yanked"

    def paste(self, after, count):
        text, linewise = self.register
        if not text and not linewise:
            return
        self.snapshot()
        if linewise:
            at = self.cy + 1 if after else self.cy
            self.lines[at:at] = text.split("\n") * count
            self.cy, self.cx = at, self.first_nonblank(at)
        else:
            line = self.lines[self.cy]
            x = min(self.cx + 1, len(line)) if after else self.cx
            parts = (line[:x] + text * count + line[x:]).split("\n")
            self.lines[self.cy:self.cy + 1] = parts
            if len(parts) == 1:
                self.cx = x + len(text) * count - 1
            else:
                self.cx = x

    def find(self, backwards=False):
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
        if self.help:
            self.help_key(k)
        elif self.mode == "COMMAND":
            self.command_key(k)
        elif self.mode == "INSERT":
            self.insert_key(k)
        else:
            self.normal_key(k)
        self.clamp()

    def help_key(self, k):
        if k in ("q", "ESC"):
            self.help = False
        elif k in ("j", "DOWN"):
            self.help_top += 1
        elif k in ("k", "UP"):
            self.help_top -= 1
        elif k in (" ", "C-d", "PGDN"):
            self.help_top += self.page
        elif k in ("C-u", "PGUP"):
            self.help_top -= self.page

    def insert_key(self, k):
        line = self.lines[self.cy]
        if k in ("ESC", "C-c"):
            self.mode = "NORMAL"
            self.cx -= 1
            self.clamp()
            self.want = self.cx
            if self.undo and self.undo[-1][0] == self.lines:
                self.undo.pop()
        elif k == "ENTER":
            self.lines[self.cy:self.cy + 1] = [line[:self.cx], line[self.cx:]]
            self.cy, self.cx = self.cy + 1, 0
        elif k == "BS":
            if self.cx:
                self.lines[self.cy] = line[:self.cx - 1] + line[self.cx:]
                self.cx -= 1
            elif self.cy:
                self.cx = len(self.lines[self.cy - 1])
                self.lines[self.cy - 1:self.cy + 1] = [self.lines[self.cy - 1] + line]
                self.cy -= 1
        elif k == "DEL":
            if self.cx < len(line):
                self.lines[self.cy] = line[:self.cx] + line[self.cx + 1:]
            elif self.cy + 1 < len(self.lines):
                self.lines[self.cy:self.cy + 2] = [line + self.lines[self.cy + 1]]
        elif k == "LEFT":
            self.cx -= 1
        elif k == "RIGHT":
            self.cx += 1
        elif k in ("UP", "DOWN", "PGUP", "PGDN"):
            y, x, _ = self.motion(k, 0)
            self.cy, self.cx = y, x
            return
        elif k == "HOME":
            self.cx = 0
        elif k == "END":
            self.cx = len(line)
        elif k == "TAB" or len(k) == 1:
            text = " " * config.TAB if k == "TAB" else k
            self.lines[self.cy] = line[:self.cx] + text + line[self.cx:]
            self.cx += len(text)
        self.clamp()
        self.want = self.cx

    def normal_key(self, k):
        visual = self.mode in ("VISUAL", "V-LINE")
        self.message = ""
        if k in ("ESC", "C-c"):
            self.mode = "NORMAL"
            self.reset_pending()
            return
        if self.prefix == "r":
            n = int(self.count or 1)
            line = self.lines[self.cy]
            if len(k) == 1 and self.cx + n <= len(line):
                self.snapshot()
                self.lines[self.cy] = line[:self.cx] + k * n + line[self.cx + n:]
                self.cx += n - 1
                self.want = self.cx
            self.reset_pending()
            return
        if len(k) == 1 and k.isascii() and k.isdigit() and (k != "0" or self.count):
            self.count = (self.count + k)[:6]
            return
        if self.prefix == "g":
            self.prefix = ""
            if k != "g":
                self.reset_pending()
                return
            k = "gg"
        elif k == "g":
            self.prefix = "g"
            return

        count = int(self.count) if self.count else 0
        if self.op:
            if count or self.op_count:
                count = (count or 1) * (self.op_count or 1)
            op = self.op
            if k == op:  # dd yy cc
                last = min(self.cy + (count or 1) - 1, len(self.lines) - 1)
                self.operate(op, (last, 0, "line"), k)
            else:
                # like vim, cw changes to the end of the word
                if op == "c" and k == "w" and self.kind_at(self.cy, self.cx):
                    line, x = self.lines[self.cy], self.cx
                    while x + 1 < len(line) and utility.kind_of(line[x + 1]) == utility.kind_of(line[x]):
                        x += 1
                    target = (self.cy, x, "incl")
                    for _ in range((count or 1) - 1):
                        y, x = self.word_end(target[0], target[1])
                        target = (y, x, "incl")
                else:
                    target = self.motion(k, count)
                if target:
                    self.operate(op, target, k)
            self.reset_pending()
            return

        target = self.motion(k, count)
        if target:
            self.cy, self.cx = target[0], target[1]
            if k not in ("j", "k", "UP", "DOWN", "C-d", "C-u", "PGUP", "PGDN"):
                self.want = 10 ** 9 if k in ("$", "END") else self.cx
            self.reset_pending()
            return

        if visual:
            self.visual_key(k)
            return

        n = count or 1
        line = self.lines[self.cy]
        if k in ("d", "c", "y"):
            self.op, self.op_count, self.count = k, count, ""
            return
        if k == "r":
            self.prefix = "r"
            return
        if k in ("i", "a", "I", "A", "o", "O"):
            self.snapshot()
            self.mode = "INSERT"
            if k == "a" and line:
                self.cx += 1
            elif k == "I":
                self.cx = self.first_nonblank(self.cy)
            elif k == "A":
                self.cx = len(line)
            elif k in ("o", "O"):
                self.cy += k == "o"
                self.lines.insert(self.cy, "")
                self.cx = 0
        elif k in ("x", "DEL", "s"):
            self.snapshot()
            self.yank_delete((self.cy, self.cx), (self.cy, min(self.cx + n, len(line))),
                             False, True)
            if k == "s":
                self.mode = "INSERT"
        elif k == "X":
            self.snapshot()
            self.yank_delete((self.cy, max(self.cx - n, 0)), (self.cy, self.cx), False, True)
        elif k in ("D", "C"):
            self.snapshot()
            self.yank_delete((self.cy, self.cx), (self.cy, len(line)), False, True)
            if k == "C":
                self.mode = "INSERT"
        elif k == "S":
            self.operate("c", (self.cy, 0, "line"), k)
        elif k == "J" and self.cy + 1 < len(self.lines):
            self.snapshot()
            for _ in range(max(n - 1, 1)):
                if self.cy + 1 >= len(self.lines):
                    break
                left = self.lines[self.cy].rstrip()
                right = self.lines.pop(self.cy + 1).lstrip()
                self.cx = len(left)
                self.lines[self.cy] = left + (" " if left and right else "") + right
        elif k in ("p", "P"):
            self.paste(k == "p", n)
        elif k == "u":
            for _ in range(n):
                self.history(self.undo, self.redo, "oldest")
        elif k == "C-r":
            for _ in range(n):
                self.history(self.redo, self.undo, "newest")
        elif k in ("v", "V"):
            self.mode = "VISUAL" if k == "v" else "V-LINE"
            self.anchor = (self.cy, self.cx)
        elif k in (":", "/"):
            self.mode = "COMMAND"
            self.cmd = k
        elif k in ("n", "N"):
            self.find(k == "N")
        self.reset_pending()

    def selection(self):
        """(start, end_exclusive, linewise) of the visual selection."""
        a, b = sorted((self.anchor, (self.cy, self.cx)))
        if self.mode == "V-LINE":
            return (a[0], 0), (b[0], len(self.lines[b[0]])), True
        return a, (b[0], min(b[1] + 1, len(self.lines[b[0]]))), False

    def visual_key(self, k):
        if k in ("d", "x", "y", "c"):
            start, end, linewise = self.selection()
            if k != "y":
                self.snapshot()
            self.yank_delete(start, end, linewise, k != "y", k == "c")
            if k == "y":
                self.cy, self.cx = start
                self.message = "yanked"
            self.mode = "INSERT" if k == "c" else "NORMAL"
        elif k in ("v", "V"):
            wanted = "VISUAL" if k == "v" else "V-LINE"
            self.mode = "NORMAL" if self.mode == wanted else wanted
        self.reset_pending()

    def command_key(self, k):
        if k in ("ESC", "C-c") or (k == "BS" and len(self.cmd) == 1):
            self.mode = "NORMAL"
        elif k == "BS":
            self.cmd = self.cmd[:-1]
        elif k == "C-u":
            self.cmd = self.cmd[0]
        elif k == "ENTER":
            kind, text = self.cmd[0], self.cmd[1:]
            self.mode = "NORMAL"
            if kind == "/":
                self.search = text or self.search
                self.find()
            else:
                self.run(text.strip())
        elif len(k) == 1:
            self.cmd += k

    def run(self, text):
        self.message = ""
        if not text:
            return
        if text.isdigit():
            self.cy = min(max(int(text) - 1, 0), len(self.lines) - 1)
            self.cx = self.want = self.first_nonblank(self.cy)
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
            if self.modified and not force:
                self.message = "unsaved changes (:wq to save, :q! to discard)"
            else:
                self.running = False
        elif name in ("w", "write"):
            self.save(arg or None, force)
        elif name in ("wq", "x", "xit"):
            if name != "wq" and not arg and not self.modified:
                self.running = False
            elif self.save(arg or None, force):
                if self.modified:
                    self.message = "wrote a copy; this buffer is still unsaved"
                else:
                    self.running = False
        elif name in ("e", "edit"):
            if self.modified and not force:
                self.message = "unsaved changes (:e! to discard)"
            elif not (arg or self.path):
                self.message = "no file name"
            else:
                try:
                    self.load(arg or self.path)
                except (OSError, UnicodeError) as e:
                    self.message = "cannot open: %s" % e
        elif name in ("split", "sp", "vsplit", "vs"):
            if not arg:
                self.message = "split is %d:%d" % (self.split, 100 - self.split)
                return
            try:
                self.split = utility.parse_split(arg, self.split)
                self.message = "split %d:%d" % (self.split, 100 - self.split)
            except ValueError as e:
                self.message = str(e)
        elif name == "set" and arg in ("nu", "number", "nonu", "nonumber"):
            self.numbers = not arg.startswith("no")
        elif name in ("help", "h"):
            self.help, self.help_top = True, 0
        else:
            self.message = "not a command: %s" % text

    def substitute(self, scope, sep, body):
        parts = re.split(r"(?<!\\)" + re.escape(sep), body)
        if len(parts) < 2 or not parts[0]:
            self.message = "usage: :%s/old/new/g"
            return
        old, new = (p.replace("\\" + sep, sep) for p in parts[:2])
        flags = parts[2] if len(parts) > 2 else ""
        rows = range(len(self.lines)) if scope else [self.cy]
        total, result = 0, list(self.lines)
        try:
            rx = re.compile(old, re.I if "i" in flags else 0)
            for y in rows:
                result[y], count = rx.subn(new, result[y], 0 if "g" in flags else 1)
                total += count
        except (re.error, IndexError) as e:
            self.message = "bad pattern: %s" % e
            return
        if total:
            self.snapshot()
            self.lines = "\n".join(result).split("\n")
        self.message = "%d replacement(s)" % total

