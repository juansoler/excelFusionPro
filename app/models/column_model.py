from pydantic import BaseModel, Field
from typing import Optional


class ColumnInfo(BaseModel):
    original_name: str
    normalized_name: str = ""
    index: int = 0
    inferred_type: str = "text"
    null_percentage: float = 0.0
    unique_values: int = 0
    sample_values: list = Field(default_factory=list)
    source_file: str = ""
    source_sheet: str = ""
    dtype: str = ""
    is_empty: bool = False
    is_duplicate_name: bool = False
    duplicate_of: Optional[int] = None
    has_formulas: bool = False
    has_errors: bool = False
    issues: list = Field(default_factory=list)


class ColumnMapping(BaseModel):
    source_file: str
    source_column: str
    source_column_index: int
    target_column: str
    confidence: float = 0.0
    match_type: str = ""
    action: str = "keep"
    merge_with: Optional[str] = None
    transformation: Optional[str] = None
    transformation_params: Optional[dict] = None
    accepted: bool = False
    suggested: bool = False
    explanation: str = ""
