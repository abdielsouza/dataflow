from dataclasses import dataclass, field
from enum import StrEnum, unique
from uuid import UUID, uuid4


@unique
class DatasetFileFormat(StrEnum):
    CSV     = ".csv"
    EXCEL   = ".xlsx"
    PARQUET = ".parquet"


@dataclass
class DatasetFile:
    filename:   str
    format:     DatasetFileFormat
    id:         UUID = field(default_factory=uuid4)
    size_bytes: int | None = None