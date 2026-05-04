from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QProgressBar, QPushButton,
    QHBoxLayout
)
from PySide6.QtCore import Qt, Signal, QThread

class ProgressDialog(QDialog):
    """Progress dialog for long-running operations."""
    
    cancelled = Signal()
    
    def __init__(self, title: str = "Procesando", 
                 message: str = "Por favor espere...",
                 cancellable: bool = True,
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(400)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self._cancelled = False
        self._setup_ui(message, cancellable)
    
    def _setup_ui(self, message, cancellable):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        self.message_label = QLabel(message)
        self.message_label.setWordWrap(True)
        layout.addWidget(self.message_label)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(0)  # Indeterminate by default
        layout.addWidget(self.progress_bar)
        
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #7f8c8d; font-size: 12px;")
        layout.addWidget(self.status_label)
        
        if cancellable:
            btn_layout = QHBoxLayout()
            btn_layout.addStretch()
            
            self.cancel_btn = QPushButton("Cancelar")
            self.cancel_btn.setObjectName("dangerBtn")
            self.cancel_btn.clicked.connect(self._on_cancel)
            btn_layout.addWidget(self.cancel_btn)
            
            layout.addLayout(btn_layout)
    
    def set_message(self, message: str):
        """Update the main message."""
        self.message_label.setText(message)
    
    def set_status(self, status: str):
        """Update the status text."""
        self.status_label.setText(status)
    
    def set_progress(self, value: int, maximum: int = 0):
        """Set progress value and optionally change to determinate mode."""
        if maximum > 0:
            self.progress_bar.setMaximum(maximum)
        self.progress_bar.setValue(value)
    
    def set_determinate(self, maximum: int = 100):
        """Switch to determinate progress mode."""
        self.progress_bar.setMaximum(maximum)
        self.progress_bar.setValue(0)
    
    def is_cancelled(self) -> bool:
        """Check if the user cancelled."""
        return self._cancelled
    
    def _on_cancel(self):
        self._cancelled = True
        self.message_label.setText("Cancelando...")
        self.cancel_btn.setEnabled(False)
        self.cancelled.emit()
    
    def closeEvent(self, event):
        if not self._cancelled:
            self._on_cancel()
        super().closeEvent(event)
