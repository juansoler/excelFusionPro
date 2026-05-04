from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFrame, QGroupBox, QTextEdit
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
import os


class SummaryPage(QWidget):
    """Page 9: Merge summary and final actions."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Resumen",
            "Fusión completada. Revise los resultados."
        )
        self._load_summary()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(15)

        # Result status
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("font-size: 20px; font-weight: bold; padding: 15px;")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)

        # Stats cards
        stats_layout = QHBoxLayout()

        self.files_card = self._make_stat_card("\U0001F4C4", "Archivos", "0")
        self.rows_card = self._make_stat_card("\U0001F4CA", "Filas totales", "0")
        self.columns_card = self._make_stat_card("\U0001F4CB", "Columnas", "0")
        self.issues_card = self._make_stat_card("\u26A0", "Problemas", "0")

        stats_layout.addWidget(self.files_card)
        stats_layout.addWidget(self.rows_card)
        stats_layout.addWidget(self.columns_card)
        stats_layout.addWidget(self.issues_card)
        layout.addLayout(stats_layout)

        # Details
        details_group = QGroupBox("Detalles de la fusión")
        details_layout = QVBoxLayout(details_group)

        self.details_text = QTextEdit()
        self.details_text.setReadOnly(True)
        self.details_text.setStyleSheet("background-color: #f8f9fa;")
        details_layout.addWidget(self.details_text)

        layout.addWidget(details_group, 1)

        # Actions
        actions_layout = QHBoxLayout()

        self.open_file_btn = QPushButton("\U0001F4C2  Abrir archivo")
        self.open_file_btn.setObjectName("primaryBtn")
        self.open_file_btn.clicked.connect(self._open_file)
        actions_layout.addWidget(self.open_file_btn)

        self.open_folder_btn = QPushButton("\U0001F4C1  Abrir ubicación")
        self.open_folder_btn.setObjectName("secondaryBtn")
        self.open_folder_btn.clicked.connect(self._open_folder)
        actions_layout.addWidget(self.open_folder_btn)

        self.new_merge_btn = QPushButton("\U0001F504  Nueva fusión")
        self.new_merge_btn.setObjectName("secondaryBtn")
        self.new_merge_btn.clicked.connect(self._new_merge)
        actions_layout.addWidget(self.new_merge_btn)

        self.save_profile_btn = QPushButton("\U0001F4BE  Guardar perfil")
        self.save_profile_btn.setObjectName("secondaryBtn")
        self.save_profile_btn.clicked.connect(self._save_profile)
        actions_layout.addWidget(self.save_profile_btn)

        actions_layout.addStretch()
        layout.addLayout(actions_layout)

    def _make_stat_card(self, icon, label, initial_value="0"):
        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_label = QLabel(icon)
        icon_label.setStyleSheet("font-size: 28px;")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(icon_label)

        value_label = QLabel(initial_value)
        value_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #2c3e50;")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(value_label)

        text_label = QLabel(label)
        text_label.setStyleSheet("font-size: 12px; color: #7f8c8d;")
        text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(text_label)

        card.value_label = value_label
        return card

    def _load_summary(self):
        result = getattr(self.main_window, 'merge_result', None)
        output_path = getattr(self.main_window, 'output_path', None)

        if not result:
            self.status_label.setText("\u23F3 Pendiente de fusión")
            self.status_label.setStyleSheet(
                "font-size: 20px; font-weight: bold; padding: 15px; color: #7f8c8d;"
            )
            return

        if result.success:
            self.status_label.setText("\u2705 Fusión completada con éxito")
            self.status_label.setStyleSheet(
                "font-size: 20px; font-weight: bold; padding: 15px; color: #27ae60;"
            )
        else:
            self.status_label.setText("\u274C La fusión encontró problemas")
            self.status_label.setStyleSheet(
                "font-size: 20px; font-weight: bold; padding: 15px; color: #e74c3c;"
            )

        # Update stat cards
        self.files_card.value_label.setText(str(result.files_processed))
        self.rows_card.value_label.setText(str(result.total_rows))
        self.columns_card.value_label.setText(str(result.total_columns))
        self.issues_card.value_label.setText(str(result.issues_found))

        # Details
        details = (
            f"<h3>Resultado de la fusión</h3>"
            f"<p><b>Archivo de salida:</b> {output_path or 'No especificado'}</p>"
            f"<table style='width:100%; border-collapse:collapse;'>"
            f"<tr><td><b>Archivos procesados:</b></td><td>{result.files_processed}</td></tr>"
            f"<tr><td><b>Archivos excluidos:</b></td><td>{result.files_excluded}</td></tr>"
            f"<tr><td><b>Hojas utilizadas:</b></td><td>{result.sheets_used}</td></tr>"
            f"<tr><td><b>Filas totales generadas:</b></td><td>{result.total_rows}</td></tr>"
            f"<tr><td><b>Columnas finales:</b></td><td>{result.total_columns}</td></tr>"
            f"<tr><td colspan=2><hr></td></tr>"
            f"<tr><td><b>Columnas mantenidas:</b></td><td>{result.columns_kept}</td></tr>"
            f"<tr><td><b>Columnas eliminadas:</b></td><td>{result.columns_dropped}</td></tr>"
            f"<tr><td><b>Columnas renombradas:</b></td><td>{result.columns_renamed}</td></tr>"
            f"<tr><td><b>Columnas fusionadas:</b></td><td>{result.columns_merged}</td></tr>"
            f"<tr><td><b>Transformaciones aplicadas:</b></td><td>{result.transformations_applied}</td></tr>"
            f"<tr><td><b>Problemas encontrados:</b></td><td>{result.issues_found}</td></tr>"
            f"<tr><td><b>Problemas resueltos:</b></td><td>{result.issues_resolved}</td></tr>"
            f"<tr><td><b>Tiempo de proceso:</b></td><td>{result.elapsed_seconds:.1f} segundos</td></tr>"
            f"</table>"
        )

        if result.errors:
            details += "<h3>Errores</h3><ul>"
            for err in result.errors[:10]:
                details += f"<li style='color:#e74c3c'>{err}</li>"
            details += "</ul>"

        self.details_text.setHtml(details)

    def _open_file(self):
        output_path = getattr(self.main_window, 'output_path', None)
        if output_path and os.path.exists(output_path):
            os.startfile(output_path)

    def _open_folder(self):
        output_path = getattr(self.main_window, 'output_path', None)
        if output_path:
            folder = os.path.dirname(output_path)
            if folder and os.path.exists(folder):
                os.startfile(folder)

    def _new_merge(self):
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self, "Nueva fusión",
            "¿Desea iniciar una nueva fusión?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.main_window.new_merge()

    def _save_profile(self):
        from PySide6.QtWidgets import QInputDialog, QMessageBox
        from app.core.profile_manager import ProfileManager

        mappings = getattr(self.main_window, 'column_mappings', [])
        if not mappings:
            QMessageBox.warning(self, "Sin datos", "No hay mapeos para guardar.")
            return

        name, ok = QInputDialog.getText(self, "Guardar perfil", "Nombre del perfil:")
        if ok and name:
            try:
                pm = ProfileManager()
                profile = pm.profile_from_mappings(name, "", mappings)
                pm.save_profile(profile)
                QMessageBox.information(
                    self, "Perfil guardado",
                    f"Perfil '{name}' guardado correctamente."
                )
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo guardar: {e}")
