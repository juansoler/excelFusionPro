from pydantic import BaseModel, Field
from typing import Optional


class Solution(BaseModel):
    action: str
    recommended: bool = False
    confidence: float = 0.0
    description: str = ""
    params: Optional[dict] = None


class Decision(BaseModel):
    issue_id: str = ""
    issue_type: str = ""
    source_file: str = ""
    source_sheet: str = ""
    source_column: Optional[str] = None
    target_column: Optional[str] = None
    solutions: list = Field(default_factory=list)
    chosen_action: Optional[str] = None
    chosen_params: Optional[dict] = None
    accepted: bool = False
    user_modified: bool = False
    explanation: str = ""
    confidence: float = 0.0
