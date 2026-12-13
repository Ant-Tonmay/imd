VERSION = "1.0"
TAB = 4
MIN_PANE = 10
HELP = """\
# imd help

Press `q` or `Esc` to close this help. `j`/`k` scroll.

## Commands
| command | action |
|---|---|
| `:w` `:w name` | save / save as (`:w!` overwrites) |
| `:q` `:q!` | quit / quit and discard changes |
| `:wq` `:x` | save and quit |
| `:e name` | open another file (`:e!` discards changes) |
| `:split 30:70` | editor 30%, preview 70% |
| `:split 30` | same as 30:70 |
| `:split +10` `:split -10` | grow / shrink the editor |
| `:split 100:0` | editor only |
| `:split 0:100` | preview only |
| `:set nu` `:set nonu` | line numbers on / off |
| `:42` | jump to line 42 |
| `:%s/old/new/g` | replace (Python regex) |
| `:help` | this screen |

## Modes
- **NORMAL** - move and run commands
- **INSERT** - `i a I A o O` to enter, `Esc` to leave
- **VISUAL** - `v` characters, `V` lines, then `d y c`
- **COMMAND** - starts with `:` or `/`

## Normal mode keys
- Move: `h j k l w b e 0 ^ $ gg G`, `Ctrl-d` `Ctrl-u`
- Edit: `x X r J D C s S`, `dd yy cc p P`
- Operators take motions: `dw`, `d$`, `cw`, `y3j`, `dG`
- Counts work: `5j`, `3dd`
- Undo `u`, redo `Ctrl-r`
- Search `/text`, then `n` / `N`
"""