from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ProfileRule(BaseModel):
    source_column: str
    target_column: str
    action: str = "keep"
    transformation: Optional[str] = None
    transformation_params: Optional[dict] = None
    is_required: bool = False


class ProfileTransform(BaseModel):
    column: str
    action: str
    params: Optional[dict] = None


class MergeProfile(BaseModel):
    name: str
    description: str = ""
    rules: list = Field(default_factory=list)
    transformations: list = Field(default_factory=list)
    merge_mode: str = "vertical"
    key_column: Optional[str] = None
    add_audit_columns: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    source_files_hash: Optional[str] = None


class TemplateColumn(BaseModel):
    name: str
    required: bool = False
    data_type: str = "text"
    description: str = ""
    validations: list = Field(default_factory=list)
    default_value: Optional[str] = None


class DestinationTemplate(BaseModel):
    name: str
    description: str = ""
    columns: list[TemplateColumn] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
