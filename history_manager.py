"""History management for imd using Memento pattern.

Handles undo/redo functionality by storing editor state snapshots.
"""


class EditorMemento:
    """Memento storing editor state for undo/redo."""
    
    def __init__(self, lines, cy, cx):
        self._lines = list(lines)
        self._cy = cy
        self._cx = cx
    
    def get_state(self):
        """Return stored state as tuple."""
        return (list(self._lines), self._cy, self._cx)


class HistoryManager:
    """Manages undo/redo history using Memento pattern."""
    
    def __init__(self, max_history=500):
        self.undo_stack = []
        self.redo_stack = []
        self.max_history = max_history
    
    def snapshot(self, lines, cy, cx):
        """Create a snapshot of current editor state."""
        memento = EditorMemento(lines, cy, cx)
        self.undo_stack.append(memento)
        
        # Limit history size
        if len(self.undo_stack) > self.max_history:
            self.undo_stack.pop(0)
        
        # Clear redo stack on new action
        self.redo_stack = []
    
    def undo(self, current_lines, current_cy, current_cx):
        """Undo last change and return previous state."""
        if not self.undo_stack:
            return None
        
        # Save current state to redo stack
        current_memento = EditorMemento(current_lines, current_cy, current_cx)
        self.redo_stack.append(current_memento)
        
        # Restore previous state
        memento = self.undo_stack.pop()
        return memento.get_state()
    
    def redo(self, current_lines, current_cy, current_cx):
        """Redo previously undone change and return state."""
        if not self.redo_stack:
            return None
        
        # Save current state to undo stack
        current_memento = EditorMemento(current_lines, current_cy, current_cx)
        self.undo_stack.append(current_memento)
        
        # Restore redo state
        memento = self.redo_stack.pop()
        return memento.get_state()
    
    def clear(self):
        """Clear all history."""
        self.undo_stack = []
        self.redo_stack = []
    
    def has_undo(self):
        """Check if undo is available."""
        return len(self.undo_stack) > 0
    
    def has_redo(self):
        """Check if redo is available."""
        return len(self.redo_stack) > 0
