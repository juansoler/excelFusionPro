from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFrame, QButtonGroup, QRadioButton
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from app.models.decision_model import Decision, Solution
from app.models.issue_model import IssueInfo

class DecisionCard(QFrame):
    """Card widget for displaying and resolving a single decision."""
    
    decision_made = Signal(Decision)
    
    def __init__(self, issue: IssueInfo, solutions: list[Solution], parent=None):
        super().__init__(parent)
        self.issue = issue
        self.solutions = solutions
        self.decision = None
        self.setObjectName("card")
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        header = QHBoxLayout()
        
        severity_color = {
            "error": "#e74c3c", "warning": "#f39c12", "info": "#3498db"
        }.get(self.issue.severity, "#7f8c8d")
        
        severity_badge = QLabel(f" {self.issue.severity.upper()} ")
        severity_badge.setStyleSheet(
            f"background-color: {severity_color}; color: white; "
            f"border-radius: 3px; padding: 2px 8px; font-size: 11px; font-weight: bold;"
        )
        header.addWidget(severity_badge)
        
        title = QLabel(f"<b>{self.issue.issue_type}</b>")
        header.addWidget(title)
        header.addStretch()
        
        if self.issue.column:
            col_label = QLabel(f"Columna: {self.issue.column}")
            col_label.setStyleSheet("color: #7f8c8d;")
            header.addWidget(col_label)
        
        layout.addLayout(header)
        
        message = QLabel(self.issue.message)
        message.setWordWrap(True)
        message.setStyleSheet("padding: 5px 0px;")
        layout.addWidget(message)
        
        if self.issue.detail:
            detail = QLabel(self.issue.detail)
            detail.setWordWrap(True)
            detail.setStyleSheet("color: #7f8c8d; font-size: 12px; padding-left: 10px;")
            layout.addWidget(detail)
        
        if self.solutions:
            solutions_label = QLabel("<b>Soluciones propuestas:</b>")
            layout.addWidget(solutions_label)
            
            self.solution_buttons = QButtonGroup()
            
            for i, solution in enumerate(self.solutions):
                sol_layout = QHBoxLayout()
                
                radio = QRadioButton(solution.description or solution.action)
                if solution.recommended:
                    radio.setText(f"{radio.text()}  (Recomendado)")
                    radio.setStyleSheet("font-weight: bold; color: #27ae60;")
                
                self.solution_buttons.addButton(radio, i)
                sol_layout.addWidget(radio)
                
                if solution.description:
                    info_label = QLabel(f"\u2139 {solution.description}")
                    info_label.setStyleSheet("color: #7f8c8d; font-size: 11px;")
                    sol_layout.addWidget(info_label)
                
                sol_layout.addStretch()
                layout.addLayout(sol_layout)
            
            for i, sol in enumerate(self.solutions):
                if sol.recommended:
                    self.solution_buttons.button(i).setChecked(True)
                    break
        
        actions = QHBoxLayout()
        actions.addStretch()
        
        reject_btn = QPushButton("Rechazar")
        reject_btn.setObjectName("dangerBtn")
        reject_btn.clicked.connect(self._on_reject)
        actions.addWidget(reject_btn)
        
        accept_btn = QPushButton("Aceptar")
        accept_btn.setObjectName("primaryBtn")
        accept_btn.clicked.connect(self._on_accept)
        actions.addWidget(accept_btn)
        
        layout.addLayout(actions)
    
    def _on_accept(self):
        """Accept the selected solution."""
        checked_id = self.solution_buttons.checkedId()
        if checked_id >= 0 and checked_id < len(self.solutions):
            solution = self.solutions[checked_id]
            decision = Decision(
                issue_id=self.issue.issue_id,
                issue_type=self.issue.issue_type,
                source_file=self.issue.file,
                source_sheet=self.issue.sheet,
                source_column=self.issue.column,
                solutions=self.solutions,
                chosen_action=solution.action,
                chosen_params=solution.params,
                accepted=True,
                confidence=solution.confidence,
                explanation=solution.description
            )
            self.decision = decision
            self.decision_made.emit(decision)
    
    def _on_reject(self):
        """Reject all solutions for this issue."""
        decision = Decision(
            issue_id=self.issue.issue_id,
            issue_type=self.issue.issue_type,
            source_file=self.issue.file,
            source_sheet=self.issue.sheet,
            source_column=self.issue.column,
            solutions=self.solutions,
            chosen_action="reject",
            accepted=False,
            user_modified=True
        )
        self.decision = decision
        self.decision_made.emit(decision)
