from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class FileStatus(str, Enum):
    PENDING = "pending"
    READ_OK = "read_ok"
    WARNING = "warning"
    INVALID = "invalid"
    EXCLUDED = "excluded"


class ExcelFileInfo(BaseModel):
    path: str
    filename: str
    extension: str
    size_bytes: int
    file_hash: Optional[str] = None
    sheets: list = Field(default_factory=list)
    status: FileStatus = FileStatus.PENDING
    issues: list = Field(default_factory=list)
    read_at: Optional[datetime] = None
    error_message: Optional[str] = None
