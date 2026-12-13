# IMD - Interactive Markdown Editor

A vim-flavored Markdown editor with live preview for the terminal. Built with Python using design patterns for clean, maintainable code.

## Features

- 🎨 **Live Markdown Preview** - See rendered output as you type
- ⌨️ **Vim-like Editing** - Modal editing (NORMAL, INSERT, VISUAL, COMMAND)
- 📝 **Full Markdown Support** - Headings, lists, code blocks, tables, links, images
- 🔄 **Undo/Redo** - Full history with Memento pattern
- 📊 **Split View** - Adjustable editor/preview ratio
- 🔍 **Search** - Regex search with n/N navigation
- 💾 **Standard Library Only** - No external dependencies!

## Installation

### Method 1: Install with pip (Recommended)

```bash
# From the project directory
pip install -e .

# Or install globally
sudo pip install .
```

After installation, you can run `imd` from anywhere:

```bash
imd myfile.md
```

### Method 2: Run directly (No installation)

```bash
# Make executable
chmod +x imd.py

# Run directly
./imd.py myfile.md

# Or with Python
python3 imd.py myfile.md
```

### Method 3: Create symlink

```bash
# Create a symlink in your local bin
mkdir -p ~/.local/bin
ln -s $(pwd)/imd.py ~/.local/bin/imd
chmod +x imd.py

# Make sure ~/.local/bin is in your PATH
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc

# Now you can run from anywhere
imd myfile.md
```

## Requirements

- Python 3.8 or higher
- Unix-like system (Linux, macOS)
- Terminal with Unicode support

## Usage

```bash
# Open a file
imd myfile.md

# Create new file
imd newfile.md

# Custom split ratio (editor:preview)
imd -s 30:70 myfile.md

# Editor only
imd -s 100:0 myfile.md

# Preview only
imd -s 0:100 myfile.md

# Hide line numbers
imd --no-numbers myfile.md

# Show help
imd --help
```

## Keyboard Shortcuts

### Normal Mode
- `h j k l` - Move cursor left/down/up/right
- `w b e` - Word forward/back/end
- `0 ^ $` - Start of line / First non-blank / End of line
- `gg G` - Go to top / bottom
- `i a I A o O` - Enter insert mode
- `v V` - Visual mode (character/line)
- `d y c p` - Delete / Yank / Change / Paste
- `u Ctrl-r` - Undo / Redo
- `/ n N` - Search / Next / Previous
- `:` - Enter command mode

### Insert Mode
- `Esc` - Return to normal mode
- Normal typing and navigation keys

### Visual Mode
- `d x` - Delete selection
- `y` - Yank (copy) selection
- `c` - Change (delete and insert)

### Command Mode
- `:w` - Save
- `:w filename` - Save as
- `:q` - Quit (fails if unsaved)
- `:q!` - Quit without saving
- `:wq` or `:x` - Save and quit
- `:e filename` - Edit another file
- `:split 30:70` - Set split ratio
- `:set nu` - Show line numbers
- `:set nonu` - Hide line numbers
- `:%s/old/new/g` - Substitute (regex)
- `:42` - Jump to line 42
- `:help` - Show help

## Architecture

The project uses several design patterns for maintainability:

- **Strategy Pattern** - UI rendering strategies (editor/preview)
- **Command Pattern** - Key handling for different modes
- **Memento Pattern** - Undo/redo state management
- **Facade Pattern** - Simplified editor interface
- **Composite Pattern** - Uniform motion handling

### Project Structure

```
imd/
├── imd.py              - Main entry point and orchestrator
├── editor.py           - Core editor state and coordination
├── ui_manager.py       - UI rendering with display strategies
├── key_handler.py      - Key handling with command pattern
├── render.py           - Markdown rendering engine
├── command_runner.py   - Command execution (:w, :q, etc.)
├── cursor_manager.py   - Cursor positioning and motions
├── edit_operations.py  - Text operations (yank/delete/paste)
├── history_manager.py  - Undo/redo with memento pattern
├── config.py           - Configuration constants
└── utility.py          - Helper functions
```

## Development

```bash
# Clone the repository
git clone <repository-url>
cd imd

# Run directly
python3 imd.py test.md

# Install in development mode
pip install -e .

# Run tests (syntax check)
python3 -m py_compile *.py
```

## Contributing

Contributions are welcome! The codebase is well-structured with clear separation of concerns:

1. Each module has a single responsibility
2. Design patterns make it easy to extend
3. All files are under 310 lines for maintainability
4. No external dependencies to manage



## Troubleshooting

**Terminal too small**: Minimum 20x4 terminal required

**Colors not working**: Make sure your terminal supports colors

**Keys not responding**: Some terminal emulators may intercept certain key combinations

**Unicode issues**: Ensure your terminal uses UTF-8 encoding

## Tips

- Use `:split 100:0` for editing without distraction
- Use `:split 0:100` for preview-only reading
- Press `Ctrl-Z` to suspend and return to shell
- Use `:w!` to force overwrite changed files
