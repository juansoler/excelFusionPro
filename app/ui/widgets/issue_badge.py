from PySide6.QtWidgets import QLabel, QWidget, QHBoxLayout
from PySide6.QtCore import Qt

class IssueBadge(QWidget):
    """Small colored badge showing issue count by severity."""
    
    def __init__(self, count: int = 0, severity: str = "warning", show_icon: bool = True, parent=None):
        super().__init__(parent)
        self.count = count
        self.severity = severity
        self.show_icon = show_icon
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(4)
        
        colors = {
            "error": ("#e74c3c", "#fadbd8"),
            "warning": ("#f39c12", "#fef9e7"),
            "info": ("#3498db", "#d6eaf8"),
            "success": ("#27ae60", "#d5f5e3"),
        }
        
        fg_color, bg_color = colors.get(self.severity, ("#7f8c8d", "#eaeded"))
        
        icons = {
            "error": "\u274C",
            "warning": "\u26A0",
            "info": "\u2139",
            "success": "\u2705",
        }
        
        text = ""
        if self.show_icon:
            text += icons.get(self.severity, "") + " "
        text += str(self.count)
        
        self.label = QLabel(text)
        self.label.setStyleSheet(
            f"background-color: {bg_color}; color: {fg_color}; "
            f"border-radius: 8px; padding: 2px 8px; "
            f"font-size: 11px; font-weight: bold;"
        )
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.label)
    
    def set_count(self, count: int):
        """Update the badge count."""
        self.count = count
        text = ""
        if self.show_icon:
            icons = {"error": "\u274C", "warning": "\u26A0", "info": "\u2139", "success": "\u2705"}
            text += icons.get(self.severity, "") + " "
        text += str(count)
        self.label.setText(text)
