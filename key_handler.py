"""Key handling module for imd using Command pattern.

Each key mode has its own handler strategy.
"""
import re
import config


class KeyCommand:
    """Base command interface for key handling."""
    
    def execute(self, editor, key):
        raise NotImplementedError


class HelpKeyCommand(KeyCommand):
    """Handle keys in help mode."""
    
    def execute(self, editor, key):
        if key in ("q", "ESC"):
            editor.help = False
        elif key in ("j", "DOWN"):
            editor.help_top += 1
        elif key in ("k", "UP"):
            editor.help_top -= 1
        elif key in (" ", "C-d", "PGDN"):
            editor.help_top += editor.page
        elif key in ("C-u", "PGUP"):
            editor.help_top -= editor.page


class InsertKeyCommand(KeyCommand):
    """Handle keys in insert mode."""
    
    def execute(self, editor, key):
        line = editor.lines[editor.cy]
        if key in ("ESC", "C-c"):
            editor.mode = "NORMAL"
            editor.cx -= 1
            editor.clamp()
            editor.want = editor.cx
            if editor.undo and editor.undo[-1][0] == editor.lines:
                editor.undo.pop()
        elif key == "ENTER":
            editor.lines[editor.cy:editor.cy + 1] = [line[:editor.cx], line[editor.cx:]]
            editor.cy, editor.cx = editor.cy + 1, 0
        elif key == "BS":
            if editor.cx:
                editor.lines[editor.cy] = line[:editor.cx - 1] + line[editor.cx:]
                editor.cx -= 1
            elif editor.cy:
                editor.cx = len(editor.lines[editor.cy - 1])
                editor.lines[editor.cy - 1:editor.cy + 1] = [editor.lines[editor.cy - 1] + line]
                editor.cy -= 1
        elif key == "DEL":
            if editor.cx < len(line):
                editor.lines[editor.cy] = line[:editor.cx] + line[editor.cx + 1:]
            elif editor.cy + 1 < len(editor.lines):
                editor.lines[editor.cy:editor.cy + 2] = [line + editor.lines[editor.cy + 1]]
        elif key == "LEFT":
            editor.cx -= 1
        elif key == "RIGHT":
            editor.cx += 1
        elif key in ("UP", "DOWN", "PGUP", "PGDN"):
            y, x, _ = editor.motion(key, 0)
            editor.cy, editor.cx = y, x
            return
        elif key == "HOME":
            editor.cx = 0
        elif key == "END":
            editor.cx = len(line)
        elif key == "TAB" or len(key) == 1:
            text = " " * config.TAB if key == "TAB" else key
            editor.lines[editor.cy] = line[:editor.cx] + text + line[editor.cx:]
            editor.cx += len(text)
        editor.clamp()
        editor.want = editor.cx


class VisualKeyCommand(KeyCommand):
    """Handle keys in visual mode."""
    
    def execute(self, editor, key):
        if key in ("d", "x", "y", "c"):
            start, end, linewise = editor.selection()
            if key != "y":
                editor.snapshot()
            editor.yank_delete(start, end, linewise, key != "y", key == "c")
            if key == "y":
                editor.cy, editor.cx = start
                editor.message = "yanked"
            editor.mode = "INSERT" if key == "c" else "NORMAL"
        elif key in ("v", "V"):
            wanted = "VISUAL" if key == "v" else "V-LINE"
            editor.mode = "NORMAL" if editor.mode == wanted else wanted
        editor.reset_pending()


class CommandKeyCommand(KeyCommand):
    """Handle keys in command mode."""
    
    def execute(self, editor, key):
        if key in ("ESC", "C-c") or (key == "BS" and len(editor.cmd) == 1):
            editor.mode = "NORMAL"
        elif key == "BS":
            editor.cmd = editor.cmd[:-1]
        elif key == "C-u":
            editor.cmd = editor.cmd[0]
        elif key == "ENTER":
            kind, text = editor.cmd[0], editor.cmd[1:]
            editor.mode = "NORMAL"
            if kind == "/":
                editor.search = text or editor.search
                editor.find()
            else:
                editor.run(text.strip())
        elif len(key) == 1:
            editor.cmd += key


class NormalKeyCommand(KeyCommand):
    """Handle keys in normal mode - most complex command."""
    
    def execute(self, editor, key):
        visual = editor.mode in ("VISUAL", "V-LINE")
        editor.message = ""
        
        if key in ("ESC", "C-c"):
            editor.mode = "NORMAL"
            editor.reset_pending()
            return
        
        # Handle 'r' prefix for replace
        if editor.prefix == "r":
            self._handle_replace(editor, key)
            return
        
        # Handle digit accumulation for counts
        if len(key) == 1 and key.isascii() and key.isdigit() and (key != "0" or editor.count):
            editor.count = (editor.count + key)[:6]
            return
        
        # Handle 'g' prefix
        if editor.prefix == "g":
            editor.prefix = ""
            if key != "g":
                editor.reset_pending()
                return
            key = "gg"
        elif key == "g":
            editor.prefix = "g"
            return

        count = int(editor.count) if editor.count else 0
        
        # Handle operators
        if editor.op:
            self._handle_operator(editor, key, count)
            return

        # Handle motions
        target = editor.motion(key, count)
        if target:
            editor.cy, editor.cx = target[0], target[1]
            if key not in ("j", "k", "UP", "DOWN", "C-d", "C-u", "PGUP", "PGDN"):
                editor.want = 10 ** 9 if key in ("$", "END") else editor.cx
            editor.reset_pending()
            return

        # Handle visual mode
        if visual:
            visual_cmd = VisualKeyCommand()
            visual_cmd.execute(editor, key)
            return

        # Handle normal mode operations
        self._handle_normal_operations(editor, key, count)
        editor.reset_pending()
    
    def _handle_replace(self, editor, key):
        """Handle replace mode."""
        n = int(editor.count or 1)
        line = editor.lines[editor.cy]
        if len(key) == 1 and editor.cx + n <= len(line):
            editor.snapshot()
            editor.lines[editor.cy] = line[:editor.cx] + key * n + line[editor.cx + n:]
            editor.cx += n - 1
            editor.want = editor.cx
        editor.reset_pending()
    
    def _handle_operator(self, editor, key, count):
        """Handle operator + motion combinations."""
        if count or editor.op_count:
            count = (count or 1) * (editor.op_count or 1)
        op = editor.op
        
        if key == op:  # dd yy cc
            last = min(editor.cy + (count or 1) - 1, len(editor.lines) - 1)
            editor.operate(op, (last, 0, "line"), key)
        else:
            # Special handling for cw
            if op == "c" and key == "w" and editor.kind_at(editor.cy, editor.cx):
                target = self._get_cw_target(editor, count)
            else:
                target = editor.motion(key, count)
            if target:
                editor.operate(op, target, key)
        editor.reset_pending()
    
    def _get_cw_target(self, editor, count):
        """Get target for cw command (special vim behavior)."""
        line, x = editor.lines[editor.cy], editor.cx
        while x + 1 < len(line) and editor.kind_at(editor.cy, x + 1) == editor.kind_at(editor.cy, x):
            x += 1
        target = (editor.cy, x, "incl")
        for _ in range((count or 1) - 1):
            y, x = editor.word_end(target[0], target[1])
            target = (y, x, "incl")
        return target
    
    def _handle_normal_operations(self, editor, key, count):
        """Handle all normal mode operations."""
        n = count or 1
        line = editor.lines[editor.cy]
        
        if key in ("d", "c", "y"):
            editor.op, editor.op_count, editor.count = key, count, ""
        elif key == "r":
            editor.prefix = "r"
        elif key in ("i", "a", "I", "A", "o", "O"):
            editor.snapshot()
            editor.mode = "INSERT"
            if key == "a" and line:
                editor.cx += 1
            elif key == "I":
                editor.cx = editor.first_nonblank(editor.cy)
            elif key == "A":
                editor.cx = len(line)
            elif key in ("o", "O"):
                editor.cy += key == "o"
                editor.lines.insert(editor.cy, "")
                editor.cx = 0
        elif key in ("x", "DEL", "s"):
            editor.snapshot()
            editor.yank_delete((editor.cy, editor.cx), (editor.cy, min(editor.cx + n, len(line))),
                             False, True)
            if key == "s":
                editor.mode = "INSERT"
        elif key == "X":
            editor.snapshot()
            editor.yank_delete((editor.cy, max(editor.cx - n, 0)), (editor.cy, editor.cx), False, True)
        elif key in ("D", "C"):
            editor.snapshot()
            editor.yank_delete((editor.cy, editor.cx), (editor.cy, len(line)), False, True)
            if key == "C":
                editor.mode = "INSERT"
        elif key == "S":
            editor.operate("c", (editor.cy, 0, "line"), key)
        elif key == "J" and editor.cy + 1 < len(editor.lines):
            editor.snapshot()
            for _ in range(max(n - 1, 1)):
                if editor.cy + 1 >= len(editor.lines):
                    break
                left = editor.lines[editor.cy].rstrip()
                right = editor.lines.pop(editor.cy + 1).lstrip()
                editor.cx = len(left)
                editor.lines[editor.cy] = left + (" " if left and right else "") + right
        elif key in ("p", "P"):
            editor.paste(key == "p", n)
        elif key == "u":
            for _ in range(n):
                editor.history(editor.undo, editor.redo, "oldest")
        elif key == "C-r":
            for _ in range(n):
                editor.history(editor.redo, editor.undo, "newest")
        elif key in ("v", "V"):
            editor.mode = "VISUAL" if key == "v" else "V-LINE"
            editor.anchor = (editor.cy, editor.cx)
        elif key in (":", "/"):
            editor.mode = "COMMAND"
            editor.cmd = key
        elif key in ("n", "N"):
            editor.find(key == "N")


class KeyHandler:
    """Main key handler using Command pattern."""
    
    def __init__(self):
        self.commands = {
            "HELP": HelpKeyCommand(),
            "INSERT": InsertKeyCommand(),
            "COMMAND": CommandKeyCommand(),
            "NORMAL": NormalKeyCommand(),
            "VISUAL": NormalKeyCommand(),  # Visual uses normal with modifications
            "V-LINE": NormalKeyCommand(),
        }
    
    def handle_key(self, editor, key):
        """Route key to appropriate command handler."""
        mode = "HELP" if editor.help else editor.mode
        command = self.commands.get(mode, self.commands["NORMAL"])
        command.execute(editor, key)
        editor.clamp()
