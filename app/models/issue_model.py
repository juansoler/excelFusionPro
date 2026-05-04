from pydantic import BaseModel
from typing import Optional


class IssueInfo(BaseModel):
    issue_id: str = ""
    issue_type: str
    severity: str = "warning"
    file: str = ""
    sheet: str = ""
    column: Optional[str] = None
    row: Optional[int] = None
    message: str = ""
    detail: str = ""
    suggested_action: Optional[str] = None
    suggested_params: Optional[dict] = None
    resolved: bool = False
    resolution: str = ""
    auto_fix_applied: bool = False
