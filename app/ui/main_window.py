from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QStackedWidget, QLabel, QFrame,
    QMenuBar, QMenu, QStatusBar, QMessageBox, QApplication, QSizePolicy
)
from PySide6.QtCore import Qt, QSize, Signal, Slot
from PySide6.QtGui import QAction, QFont, QIcon

from app.ui.pages.file_selection_page import FileSelectionPage
from app.ui.pages.sheet_selection_page import SheetSelectionPage
from app.ui.pages.header_selection_page import HeaderSelectionPage
from app.ui.pages.preprocessing_page import PreprocessingPage
from app.ui.pages.compatibility_report_page import CompatibilityReportPage
from app.ui.pages.column_mapping_page import ColumnMappingPage
from app.ui.pages.validation_page import ValidationPage
from app.ui.pages.export_page import ExportPage
from app.ui.pages.summary_page import SummaryPage


class MainWindow(QMainWindow):
    """Main application window with wizard-style interface."""

    step_changed = Signal(int)

    STEPS = [
        ("\U0001F4C1", "1. Archivos"),
        ("\U0001F4C4", "2. Hojas"),
        ("\U0001F4CB", "3. Cabeceras"),
        ("\U0001F50D", "4. Preprocesado"),
        ("\U0001F4CA", "5. Compatibilidad"),
        ("\U0001F91D", "6. Mapeo"),
        ("\u2705", "7. Validaciones"),
        ("\U0001F4E4", "8. Exportar"),
        ("\U0001F4CB", "9. Resumen"),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Excel Fusion Pro Portable v2")
        self.setMinimumSize(1200, 750)
        self.resize(1400, 850)
        self.current_step = 0
        self.completed_steps = set()
        self._setup_ui()
        self._setup_menu()
        self._apply_stylesheet()

    def _setup_ui(self):
        """Set up the main UI layout."""
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = self._create_sidebar()
        main_layout.addWidget(sidebar)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.page_title_label = QLabel("")
        self.page_title_label.setObjectName("pageTitle")
        self.page_subtitle_label = QLabel("")
        self.page_subtitle_label.setObjectName("pageSubtitle")

        self.step_indicator = QLabel("")
        self.step_indicator.setObjectName("stepIndicator")

        separator = QFrame()
        separator.setObjectName("separator")
        separator.setFrameShape(QFrame.Shape.HLine)

        self.pages_stack = QStackedWidget()
        self._create_pages()

        nav_bar = self._create_nav_bar()

        right_layout.addWidget(self.page_title_label)
        right_layout.addWidget(self.page_subtitle_label)
        right_layout.addWidget(self.step_indicator)
        right_layout.addWidget(separator)
        right_layout.addWidget(self.pages_stack, 1)
        right_layout.addWidget(nav_bar)

        main_layout.addWidget(right_widget, 1)

        self.go_to_step(0)

    def _create_sidebar(self) -> QWidget:
        """Create the left sidebar with navigation buttons."""
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title = QLabel("Excel Fusion Pro")
        title.setObjectName("appTitle")
        version = QLabel("v2.0 Portable")
        version.setObjectName("appVersion")
        layout.addWidget(title)
        layout.addWidget(version)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background-color: #34495e; min-height: 1px;")
        layout.addWidget(sep)
        layout.addSpacing(10)

        self.step_buttons = []
        for i, (icon, text) in enumerate(self.STEPS):
            btn = QPushButton(f"  {icon}  {text}")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, idx=i: self.go_to_step(idx))
            self.step_buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch()

        bottom_label = QLabel("  Portable Edition")
        bottom_label.setStyleSheet("color: #7f8c8d; font-size: 10px; padding: 10px;")
        layout.addWidget(bottom_label)

        return sidebar

    def _create_pages(self):
        """Create all wizard pages and add to stacked widget."""
        self.file_page = FileSelectionPage(self)
        self.sheet_page = SheetSelectionPage(self)
        self.header_page = HeaderSelectionPage(self)
        self.preprocess_page = PreprocessingPage(self)
        self.compat_page = CompatibilityReportPage(self)
        self.mapping_page = ColumnMappingPage(self)
        self.validation_page = ValidationPage(self)
        self.export_page = ExportPage(self)
        self.summary_page = SummaryPage(self)

        self.pages_stack.addWidget(self.file_page)
        self.pages_stack.addWidget(self.sheet_page)
        self.pages_stack.addWidget(self.header_page)
        self.pages_stack.addWidget(self.preprocess_page)
        self.pages_stack.addWidget(self.compat_page)
        self.pages_stack.addWidget(self.mapping_page)
        self.pages_stack.addWidget(self.validation_page)

        # Flags for async operations
        self.preprocessing_ready = False
        self.validation_ready = False

        # Connect preprocessing/validation done signals to downstream pages
        self.preprocess_page.preprocessing_done.connect(self._on_preprocessing_done)
        self.validation_page.validation_complete.connect(self._on_validation_done)
        self.pages_stack.addWidget(self.export_page)
        self.pages_stack.addWidget(self.summary_page)

    def _create_nav_bar(self) -> QWidget:
        """Create bottom navigation bar with Back, Next, and action buttons."""
        nav_bar = QWidget()
        nav_bar.setObjectName("navBar")
        layout = QHBoxLayout(nav_bar)
        layout.setContentsMargins(30, 12, 30, 12)

        self.back_btn = QPushButton("\u25C0  Anterior")
        self.back_btn.setObjectName("secondaryBtn")
        self.back_btn.clicked.connect(self.go_back)

        layout.addWidget(self.back_btn)
        layout.addStretch()

        self.step_label = QLabel("Paso 1 de 9")
        self.step_label.setStyleSheet("color: #7f8c8d;")
        layout.addWidget(self.step_label)
        layout.addStretch()

        self.next_btn = QPushButton("Siguiente  \u25B6")
        self.next_btn.setObjectName("primaryBtn")
        self.next_btn.clicked.connect(self.go_next)

        layout.addWidget(self.next_btn)

        return nav_bar

    def _setup_menu(self):
        """Set up the menu bar."""
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&Archivo")

        new_action = QAction("&Nueva fusión", self)
        new_action.setShortcut("Ctrl+N")
        new_action.triggered.connect(self.new_merge)
        file_menu.addAction(new_action)

        file_menu.addSeparator()

        load_profile_action = QAction("&Cargar perfil...", self)
        load_profile_action.setShortcut("Ctrl+O")
        load_profile_action.triggered.connect(self.load_profile)
        file_menu.addAction(load_profile_action)

        save_profile_action = QAction("&Guardar perfil", self)
        save_profile_action.setShortcut("Ctrl+S")
        save_profile_action.triggered.connect(self.save_profile)
        file_menu.addAction(save_profile_action)

        file_menu.addSeparator()

        exit_action = QAction("&Salir", self)
        exit_action.setShortcut("Alt+F4")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        help_menu = menubar.addMenu("A&yuda")

        about_action = QAction("&Acerca de", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def _apply_stylesheet(self):
        """Load and apply the QSS stylesheet."""
        import os
        style_path = os.path.join(os.path.dirname(__file__), 'styles', 'app.qss')
        if os.path.exists(style_path):
            with open(style_path, 'r', encoding='utf-8') as f:
                self.setStyleSheet(f.read())

    def go_to_step(self, step: int):
        """Navigate to a specific step."""
        if 0 <= step < len(self.STEPS):
            self.current_step = step
            self.pages_stack.setCurrentIndex(step)

            for i, btn in enumerate(self.step_buttons):
                btn.setChecked(i == step)
                if i in self.completed_steps:
                    btn.setStyleSheet("color: #27ae60;")

            self.step_label.setText(f"Paso {step + 1} de {len(self.STEPS)}")

            self.back_btn.setEnabled(step > 0)
            self.next_btn.setEnabled(step < len(self.STEPS) - 1)

            self.completed_steps.add(step)

            current_page = self.pages_stack.currentWidget()
            if hasattr(current_page, 'on_activate'):
                current_page.on_activate()

            self.step_changed.emit(step)

    def go_next(self):
        """Go to next step."""
        if self.current_step < len(self.STEPS) - 1:
            self.go_to_step(self.current_step + 1)

    def set_next_enabled(self, enabled: bool):
        """Enable or disable the Next button (used by pages during async work)."""
        self.next_btn.setEnabled(enabled)
        if not enabled:
            self.next_btn.setText("Procesando...")
        else:
            self.next_btn.setText("Siguiente  \u25B6")

    def _on_preprocessing_done(self):
        """Called when preprocessing finishes. Refreshes downstream pages if active."""
        self.preprocessing_ready = True
        current = self.pages_stack.currentWidget()
        if current is self.compat_page:
            self.compat_page._run_or_wait()
        elif current is self.mapping_page:
            self.mapping_page.on_activate()

    def _on_validation_done(self):
        """Called when validation finishes. Re-enables Next."""
        self.set_next_enabled(True)

    def go_back(self):
        """Go to previous step."""
        if self.current_step > 0:
            self.go_to_step(self.current_step - 1)

    def set_page_info(self, title: str, subtitle: str = ""):
        """Set the page title and subtitle."""
        self.page_title_label.setText(title)
        self.page_subtitle_label.setText(subtitle)

    def new_merge(self):
        """Start a new merge (reset everything)."""
        reply = QMessageBox.question(
            self, "Nueva fusión",
            "¿Desea iniciar una nueva fusión? Se perderán los datos actuales.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.completed_steps.clear()
            self.go_to_step(0)

    def load_profile(self):
        """Load a saved profile."""
        from PySide6.QtWidgets import QFileDialog
        from app.core.profile_manager import ProfileManager
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Cargar perfil", "", "Perfiles JSON (*.json)"
        )
        if filepath:
            try:
                pm = ProfileManager()
                profile = pm.import_profile(filepath)
                QMessageBox.information(self, "Perfil cargado",
                    f"Perfil '{profile.name}' cargado correctamente.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo cargar el perfil: {e}")

    def save_profile(self):
        """Save current session as a profile."""
        QMessageBox.information(self, "Guardar perfil",
            "La función de guardar perfil estará disponible al finalizar el mapeo de columnas.")

    def show_about(self):
        """Show about dialog."""
        QMessageBox.about(self, "Acerca de Excel Fusion Pro",
            "<h3>Excel Fusion Pro Portable v2</h3>"
            "<p>Asistente inteligente de normalización, validación y fusión de datos Excel.</p>"
            "<p>Versión portable — no requiere instalación.</p>"
            "<p>Desarrollado con Python, PySide6 y pandas.</p>")

    def closeEvent(self, event):
        """Handle window close event."""
        reply = QMessageBox.question(
            self, "Salir",
            "¿Está seguro de que desea salir?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            event.accept()
        else:
            event.ignore()
