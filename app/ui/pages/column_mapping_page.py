from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox,
    QLineEdit, QFrame, QGroupBox, QScrollArea, QAbstractItemView,
    QSplitter, QProgressBar, QApplication
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QColor, QFont
import os

from app.models.column_model import ColumnMapping
from app.config.constants import *


class ColumnMappingPage(QWidget):
    """Page 6: Column mapping — the central decision interface."""

    mappings_updated = Signal(list)

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.mappings = []
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._poll_for_data)
        self._poll_count = 0
        self._setup_ui()

    def on_activate(self):
        analyses = getattr(self.main_window, 'analyses', None)
        ready = getattr(self.main_window, 'preprocessing_ready', False)
        mappings = getattr(self.main_window, 'column_mappings', None)

        if analyses and mappings:
            self._stop_waiting()
            self.main_window.set_page_info(
                "Mapeo de columnas",
                "Revise c\u00f3mo se unir\u00e1n las columnas de cada archivo"
            )
            self._load_mappings()
            self.main_window.set_next_enabled(True)
        elif ready and not analyses:
            self._stop_waiting()
            self.main_window.set_page_info(
                "Mapeo de columnas",
                "Error en el preprocesado"
            )
            self.waiting_label.setText(
                "\u274C  El preprocesado termin\u00f3 pero no hay datos.\n"
                "Vuelva al paso 2 y seleccione las hojas."
            )
            self.waiting_label.setStyleSheet(
                "color: #e74c3c; font-size: 14px; padding: 20px;"
            )
            self.waiting_label.setVisible(True)
            self.waiting_progress.setVisible(False)
            self.main_window.set_next_enabled(False)
        else:
            self._show_waiting()
            self._poll_count = 0
            self._poll_timer.start(500)

    def _poll_for_data(self):
        self._poll_count += 1
        analyses = getattr(self.main_window, 'analyses', None)
        ready = getattr(self.main_window, 'preprocessing_ready', False)
        mappings = getattr(self.main_window, 'column_mappings', None)

        if analyses and mappings:
            self._poll_timer.stop()
            self._stop_waiting()
            self.main_window.set_page_info(
                "Mapeo de columnas",
                "Revise c\u00f3mo se unir\u00e1n las columnas de cada archivo"
            )
            self._load_mappings()
            self.main_window.set_next_enabled(True)
        elif ready and self._poll_count > 2:
            self._poll_timer.stop()
            self._stop_waiting()
            self.waiting_label.setText(
                "\u274C  No se pudieron procesar los archivos.\n"
                "Vuelva al paso 2 y verifique la selecci\u00f3n de hojas."
            )
            self.waiting_label.setStyleSheet(
                "color: #e74c3c; font-size: 14px; padding: 20px;"
            )
            self.waiting_label.setVisible(True)
            self.waiting_progress.setVisible(False)
        elif self._poll_count > 60:
            self._poll_timer.stop()
            self._stop_waiting()
            self.waiting_label.setText(
                "\u23F0  Tiempo de espera agotado.\n"
                "Vuelva al paso 4 y verifique el preprocesado."
            )
            self.waiting_label.setStyleSheet(
                "color: #f39c12; font-size: 14px; padding: 20px;"
            )
            self.waiting_label.setVisible(True)
            self.waiting_progress.setVisible(False)

    def _show_waiting(self):
        self.main_window.set_page_info(
            "Mapeo de columnas",
            "Esperando a que terminen el preprocesado y la compatibilidad..."
        )
        self.waiting_label.setText(
            "\u23F3  Esperando a que terminen el preprocesado y el an\u00e1lisis de compatibilidad..."
        )
        self.waiting_label.setStyleSheet(
            "color: #7f8c8d; font-size: 14px; padding: 20px;"
        )
        self.waiting_label.setVisible(True)
        self.waiting_progress.setVisible(True)
        self.main_window.set_next_enabled(False)

    def _stop_waiting(self):
        self._poll_timer.stop()
        self.waiting_label.setVisible(False)
        self.waiting_progress.setVisible(False)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(10)

        # Quick recipes bar
        recipes_layout = QHBoxLayout()

        self.recipe_common_btn = QPushButton("\U0001F91D  Solo comunes")
        self.recipe_common_btn.setObjectName("secondaryBtn")
        self.recipe_common_btn.setToolTip("Fusionar solo columnas presentes en todos los archivos")
        self.recipe_common_btn.clicked.connect(lambda: self._apply_recipe("common"))
        recipes_layout.addWidget(self.recipe_common_btn)

        self.recipe_all_btn = QPushButton("\U0001F4E6  Fusionar todo")
        self.recipe_all_btn.setObjectName("secondaryBtn")
        self.recipe_all_btn.setToolTip("Incluir todas las columnas de todos los archivos")
        self.recipe_all_btn.clicked.connect(lambda: self._apply_recipe("all"))
        recipes_layout.addWidget(self.recipe_all_btn)

        self.recipe_accept_btn = QPushButton("\u2705  Aceptar >90%")
        self.recipe_accept_btn.setObjectName("primaryBtn")
        self.recipe_accept_btn.setToolTip("Aceptar automáticamente sugerencias con confianza superior al 90%")
        self.recipe_accept_btn.clicked.connect(lambda: self._apply_recipe("accept_high"))
        recipes_layout.addWidget(self.recipe_accept_btn)

        self.recipe_reset_btn = QPushButton("\U0001F504  Restablecer")
        self.recipe_reset_btn.setObjectName("secondaryBtn")
        self.recipe_reset_btn.clicked.connect(lambda: self._apply_recipe("reset"))
        recipes_layout.addWidget(self.recipe_reset_btn)

        recipes_layout.addStretch()

        # Search
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("\U0001F50D  Buscar columna...")
        self.search_input.setMaximumWidth(250)
        self.search_input.textChanged.connect(self._filter_table)
        recipes_layout.addWidget(self.search_input)

        layout.addLayout(recipes_layout)

        # Waiting indicator
        self.waiting_progress = QProgressBar()
        self.waiting_progress.setMaximum(0)
        self.waiting_progress.setVisible(False)
        layout.addWidget(self.waiting_progress)

        self.waiting_label = QLabel(
            "\u23F3  Esperando a que termine el preprocesado de archivos..."
        )
        self.waiting_label.setStyleSheet(
            "color: #7f8c8d; font-size: 14px; padding: 20px;"
        )
        self.waiting_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.waiting_label.setVisible(False)
        layout.addWidget(self.waiting_label)

        # Stats bar
        stats_layout = QHBoxLayout()
        self.stats_label = QLabel("")
        self.stats_label.setStyleSheet("color: #7f8c8d; font-size: 12px;")
        stats_layout.addWidget(self.stats_label)
        stats_layout.addStretch()
        layout.addLayout(stats_layout)

        # Main mapping table
        self.mapping_table = QTableWidget()
        self.mapping_table.setColumnCount(8)
        self.mapping_table.setHorizontalHeaderLabels([
            "Archivo", "Columna original", "Columna destino",
            "Tipo", "Confianza", "Acción", "Estado", "Muestra"
        ])
        self.mapping_table.setAlternatingRowColors(True)
        self.mapping_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.mapping_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.mapping_table.horizontalHeader().setStretchLastSection(True)
        self.mapping_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.mapping_table.setColumnWidth(0, 140)
        self.mapping_table.setColumnWidth(1, 160)
        self.mapping_table.setColumnWidth(2, 160)
        self.mapping_table.setColumnWidth(3, 80)
        self.mapping_table.setColumnWidth(4, 80)
        self.mapping_table.setColumnWidth(5, 100)
        self.mapping_table.setColumnWidth(6, 80)
        self.mapping_table.cellClicked.connect(self._on_cell_clicked)

        layout.addWidget(self.mapping_table, 1)

        # Legend
        legend_layout = QHBoxLayout()
        legend_layout.addWidget(self._legend_item("#27ae60", "Coincidencia fuerte (\u226590%)"))
        legend_layout.addWidget(self._legend_item("#f39c12", "Sugerencia probable (75-89%)"))
        legend_layout.addWidget(self._legend_item("#e67e22", "Sugerencia débil (60-74%)"))
        legend_layout.addWidget(self._legend_item("#95a5a6", "Columna distinta (<60%)"))
        legend_layout.addStretch()
        layout.addLayout(legend_layout)

    def _legend_item(self, color, text):
        w = QWidget()
        l = QHBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        dot = QLabel("\u25CF")
        dot.setStyleSheet(f"color: {color}; font-size: 14px;")
        l.addWidget(dot)
        l.addWidget(QLabel(text))
        return w

    def _load_mappings(self):
        self.mapping_table.setRowCount(0)
        self.mappings = []

        saved_mappings = getattr(self.main_window, 'column_mappings', None)

        if not saved_mappings:
            return

        self.mappings = saved_mappings

        for mapping in self.mappings:
            self._add_mapping_row(mapping)

        self._update_stats()

    def _add_mapping_row(self, mapping: ColumnMapping):
        row = self.mapping_table.rowCount()
        self.mapping_table.insertRow(row)
        self.mapping_table.setRowHeight(row, 32)

        combo_style = (
            "QComboBox { "
            "  color: #2c3e50; "
            "  background-color: white; "
            "  border: 1px solid #dfe6e9; "
            "  border-radius: 3px; "
            "  padding: 2px 6px; "
            "  font-size: 12px; "
            "} "
            "QComboBox:hover { border-color: #3498db; } "
            "QComboBox QAbstractItemView { "
            "  color: #2c3e50; "
            "  background-color: white; "
            "  selection-background-color: #3498db; "
            "  selection-color: white; "
            "} "
            "QComboBox::drop-down { "
            "  subcontrol-origin: padding; "
            "  subcontrol-position: top right; "
            "  width: 16px; "
            "  border-left: 1px solid #dfe6e9; "
            "}"
        )

        # File
        self.mapping_table.setItem(row, 0, QTableWidgetItem(mapping.source_file))

        # Original column
        self.mapping_table.setItem(row, 1, QTableWidgetItem(mapping.source_column))

        # Target column (editable via combo)
        target_combo = QComboBox()
        target_combo.setEditable(True)
        target_combo.addItem(mapping.target_column)
        target_combo.setCurrentText(mapping.target_column)
        target_combo.setStyleSheet(combo_style)
        target_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        target_combo.currentTextChanged.connect(
            lambda text, m=mapping: setattr(m, 'target_column', text)
        )
        self.mapping_table.setCellWidget(row, 2, target_combo)
        # Force the combo to fill the cell width
        target_combo.resize(self.mapping_table.columnWidth(2) - 4, 28)

        # Type
        type_item = QTableWidgetItem(mapping.match_type or "text")
        type_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mapping_table.setItem(row, 3, type_item)

        # Confidence
        conf_item = QTableWidgetItem(f"{mapping.confidence:.0f}%")
        conf_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

        # Color code confidence
        if mapping.confidence >= 90:
            conf_item.setForeground(QColor("#27ae60"))
            conf_item.setFont(QFont("", -1, QFont.Weight.Bold))
        elif mapping.confidence >= 75:
            conf_item.setForeground(QColor("#f39c12"))
            conf_item.setFont(QFont("", -1, QFont.Weight.Bold))
        elif mapping.confidence >= 60:
            conf_item.setForeground(QColor("#e67e22"))
        else:
            conf_item.setForeground(QColor("#95a5a6"))

        self.mapping_table.setItem(row, 4, conf_item)

        # Action combo
        action_combo = QComboBox()
        action_combo.addItems([
            "Mantener", "Eliminar", "Renombrar",
            "Fusionar con...", "Crear nueva"
        ])
        action_combo.setStyleSheet(combo_style)

        action_map = {
            "keep": "Mantener",
            "drop": "Eliminar",
            "rename": "Renombrar",
            "merge": "Fusionar con...",
            "create": "Crear nueva"
        }
        current_action_text = action_map.get(mapping.action, "Mantener")
        action_combo.setCurrentText(current_action_text)

        action_combo.currentTextChanged.connect(
            lambda text, m=mapping: self._on_action_changed(m, text)
        )
        self.mapping_table.setCellWidget(row, 5, action_combo)
        action_combo.resize(self.mapping_table.columnWidth(5) - 4, 28)

        # Status check
        status_label = QLabel("\u2705" if mapping.accepted else "\u23F3")
        status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mapping_table.setCellWidget(row, 6, status_label)

        # Sample preview button
        preview_btn = QPushButton("Ver datos")
        preview_btn.setObjectName("secondaryBtn")
        preview_btn.setFont(QFont(preview_btn.font().family(), 10))
        preview_btn.setFixedHeight(24)
        preview_btn.clicked.connect(lambda checked, m=mapping: self._show_preview(m))
        self.mapping_table.setCellWidget(row, 7, preview_btn)

        # Store mapping reference in row
        self.mapping_table.item(row, 0).setData(Qt.ItemDataRole.UserRole, mapping)

    def _on_action_changed(self, mapping, action_text):
        action_map = {
            "Mantener": "keep",
            "Eliminar": "drop",
            "Renombrar": "rename",
            "Fusionar con...": "merge",
            "Crear nueva": "create"
        }
        mapping.action = action_map.get(action_text, "keep")

    def _on_cell_clicked(self, row, col):
        if col == 6:
            item = self.mapping_table.item(row, 0)
            if item:
                mapping = item.data(Qt.ItemDataRole.UserRole)
                mapping.accepted = not mapping.accepted
                status_widget = self.mapping_table.cellWidget(row, 6)
                if isinstance(status_widget, QLabel):
                    status_widget.setText("\u2705" if mapping.accepted else "\u23F3")

    def _show_preview(self, mapping):
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QTextEdit
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Vista previa: {mapping.source_column}")
        dialog.resize(500, 300)

        layout = QVBoxLayout(dialog)
        text = QTextEdit()
        text.setReadOnly(True)

        analyses = getattr(self.main_window, 'analyses', {})
        samples = []
        for (file_path, sheet_name), analysis in analyses.items():
            if os.path.basename(file_path) == mapping.source_file:
                for col in analysis.get('columns', []):
                    if hasattr(col, 'original_name') and col.original_name == mapping.source_column:
                        samples = getattr(col, 'sample_values', [])[:10]
                        break

        text.setPlainText(
            f"Columna: {mapping.source_column}\n"
            f"Archivo: {mapping.source_file}\n"
            f"Confianza: {mapping.confidence:.0f}%\n\n"
            f"Valores de muestra:\n" +
            "\n".join(f"  {s}" for s in samples)
        )
        layout.addWidget(text)
        dialog.exec()

    def _apply_recipe(self, recipe: str):
        for row in range(self.mapping_table.rowCount()):
            item = self.mapping_table.item(row, 0)
            if not item:
                continue
            mapping = item.data(Qt.ItemDataRole.UserRole)

            if recipe == "common":
                mapping.accepted = mapping.confidence >= 60
            elif recipe == "all":
                mapping.accepted = True
            elif recipe == "accept_high":
                if mapping.confidence >= 90:
                    mapping.accepted = True
            elif recipe == "reset":
                mapping.accepted = mapping.suggested

            status_widget = self.mapping_table.cellWidget(row, 6)
            if isinstance(status_widget, QLabel):
                status_widget.setText("\u2705" if mapping.accepted else "\u23F3")

        self._update_stats()

    def _filter_table(self, text):
        for row in range(self.mapping_table.rowCount()):
            item = self.mapping_table.item(row, 1)
            show = True
            if text:
                show = False
                if item and text.lower() in item.text().lower():
                    show = True
                combo = self.mapping_table.cellWidget(row, 2)
                if combo and isinstance(combo, QComboBox) and text.lower() in combo.currentText().lower():
                    show = True
            self.mapping_table.setRowHidden(row, not show)

    def _update_stats(self):
        total = len(self.mappings)
        accepted = sum(1 for m in self.mappings if m.accepted)
        dropped = sum(1 for m in self.mappings if m.action == "drop" and m.accepted)
        merged = sum(1 for m in self.mappings if m.action == "merge" and m.accepted)

        self.stats_label.setText(
            f"Total: {total} columnas | Aceptadas: {accepted} | "
            f"Eliminadas: {dropped} | Fusionadas: {merged} | "
            f"Columnas finales: ~{accepted - dropped - merged}"
        )
