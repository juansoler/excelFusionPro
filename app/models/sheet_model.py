from pydantic import BaseModel, Field
from typing import Optional


class SheetInfo(BaseModel):
    name: str
    index: int = 0
    selected: bool = False
    header_row: Optional[int] = None
    detected_header_row: Optional[int] = None
    rows_count: int = 0
    columns_count: int = 0
    visible: bool = True
    has_data: bool = False
    preview_rows: list = Field(default_factory=list)
    issues: list = Field(default_factory=list)
