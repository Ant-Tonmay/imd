#!/usr/bin/env python3
"""imd - a vim-flavoured Markdown editor with live preview for the terminal.

Left pane: source text. Right pane: rendered preview.
Refactored using design patterns: Strategy, Command, Memento.
"""

import argparse
import curses
import locale
import os
import re
import signal
import sys
import tempfile
import warnings

import config
import utility
import render
from editor import Editor
from ui_manager import UI
from key_handler import KeyHandler


KEYS = {
    curses.KEY_LEFT: "LEFT", curses.KEY_RIGHT: "RIGHT", curses.KEY_UP: "UP",
    curses.KEY_DOWN: "DOWN", curses.KEY_BACKSPACE: "BS", curses.KEY_DC: "DEL",
    curses.KEY_HOME: "HOME", curses.KEY_END: "END", curses.KEY_PPAGE: "PGUP",
    curses.KEY_NPAGE: "PGDN", curses.KEY_ENTER: "ENTER",
}


def translate(raw):
    """Translate raw key input to standardized key name."""
    if isinstance(raw, int):
        return KEYS.get(raw)
    if raw in ("\n", "\r"):
        return "ENTER"
    if raw in ("\x7f", "\x08"):
        return "BS"
    if raw == "\x1b":
        return "ESC"
    if raw == "\t":
        return "TAB"
    if len(raw) == 1 and ord(raw) < 32:
        return "C-" + chr(ord(raw) + 96)
    return raw


def recover(ed):
    """Keep unsaved work if the terminal closes or the process is killed."""
    if not ed.modified or ed.recovered == ed.lines:
        return
    ed.recovered = list(ed.lines)
    name = os.path.basename(ed.path or "untitled.md")
    folder = os.path.dirname(os.path.abspath(ed.path or name))
    fd, _ = tempfile.mkstemp(prefix=name + ".", suffix=".recovered", dir=folder)
    with os.fdopen(fd, "wb") as f:
        f.write(ed.data())


def run_ui(screen, ed):
    """Main UI loop."""
    curses.raw()
    screen.keypad(True)
    ui = UI(screen, ed)
    key_handler = KeyHandler()

    def killed(signum, frame):
        recover(ed)
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, killed)
    signal.signal(signal.SIGHUP, killed)

    failures = 0
    while ed.running:
        ui.draw(render.render_markdown)
        pending = []
        try:
            pending.append(screen.get_wch())
            failures = 0
        except curses.error:
            failures += 1
            if failures > 1000:
                recover(ed)
                return
            continue
        
        # Drain queue for paste operations
        screen.nodelay(True)
        while len(pending) < 5000:
            try:
                pending.append(screen.get_wch())
            except curses.error:
                break
        screen.nodelay(False)
        
        for raw in pending:
            k = translate(raw)
            if k == "C-z":
                curses.endwin()
                os.kill(os.getpid(), signal.SIGTSTP)
                screen.refresh()
            elif k:
                # Preview-only mode scrolling
                if (ed.split <= 0 and not ed.help and ed.mode == "NORMAL"
                        and scroll_preview(ed, k)):
                    continue
                key_handler.handle_key(ed, k)
            if not ed.running:
                break


def scroll_preview(ed, k):
    """Handle preview scrolling in preview-only mode."""
    steps = {"j": 1, "DOWN": 1, "k": -1, "UP": -1, "C-d": ed.page // 2,
             "C-u": -(ed.page // 2), " ": ed.page, "PGDN": ed.page,
             "PGUP": -ed.page, "g": -10 ** 9, "G": 10 ** 9}
    if k in steps:
        ed.preview_top = max(ed.preview_top + steps[k], 0)
        return True
    if k not in (":", "/", "n", "N", "ESC", "C-c"):
        ed.message = "editor is hidden - :split 50:50 to edit"
        return True
    return False


def main(argv=None):
    """Main entry point."""
    parser = argparse.ArgumentParser(
        prog="imd", description="Vim-style Markdown editor with live preview.")
    parser.add_argument("file", nargs="?", help="markdown file to open or create")
    parser.add_argument("-s", "--split", default="50:50",
                        help="editor:preview ratio, e.g. 30:70 (default 50:50)")
    parser.add_argument("--no-numbers", action="store_true", help="hide line numbers")
    parser.add_argument("--version", action="version", version="imd " + config.VERSION)
    args = parser.parse_args(argv)
    
    try:
        split = utility.parse_split(args.split, 50)
        ed = Editor(args.file, split, not args.no_numbers)
    except ValueError as e:
        sys.exit("imd: %s" % e)
    except OSError as e:
        sys.exit("imd: %s" % e)
    
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("imd: needs an interactive terminal")
    
    locale.setlocale(locale.LC_ALL, "")
    warnings.filterwarnings("ignore")
    os.environ.setdefault("ESCDELAY", "25")
    
    try:
        curses.wrapper(run_ui, ed)
    except KeyboardInterrupt:
        pass
    except Exception:
        recover(ed)
        raise


if __name__ == "__main__":
    main()
