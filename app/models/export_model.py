from pydantic import BaseModel, Field
from typing import Optional


class ExportConfig(BaseModel):
    output_path: str
    format: str = "xlsx"
    merge_mode: str = "complete"
    key_column: Optional[str] = None
    add_audit_columns: bool = True
    include_report: bool = True
    save_profile: bool = False
    profile_name: str = ""
    template_name: Optional[str] = None


class MergeResult(BaseModel):
    success: bool
    output_file: str = ""
    total_rows: int = 0
    total_columns: int = 0
    files_processed: int = 0
    files_excluded: int = 0
    sheets_used: int = 0
    issues_found: int = 0
    issues_resolved: int = 0
    transformations_applied: int = 0
    columns_kept: int = 0
    columns_dropped: int = 0
    columns_renamed: int = 0
    columns_merged: int = 0
    columns_created: int = 0
    elapsed_seconds: float = 0.0
    errors: list = Field(default_factory=list)
    warnings: list = Field(default_factory=list)
