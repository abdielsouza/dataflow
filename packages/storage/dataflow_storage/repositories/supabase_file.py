"""Private dataset file storage backed by Supabase Storage."""

from pathlib import PurePosixPath
from typing import Any
from uuid import UUID

from dataflow_domain import DatasetFile, DatasetFileFormat, User

from ..config import SupabaseConfig

_FORMAT_CONTENT_TYPES = {
    DatasetFileFormat.CSV: "text/csv",
    DatasetFileFormat.EXCEL: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    DatasetFileFormat.PARQUET: "application/vnd.apache.parquet",
}
_PAGE_SIZE = 1000


class SupabaseFileRepository:
    """Stores each user's datasets under a private, owner-scoped object prefix."""

    def __init__(self, client: Any | None = None, bucket_name: str | None = "Dataset Files") -> None:
        self._client = client
        self._bucket_name = bucket_name

    def save_file(self, owner: User, filename: str, content: bytes) -> DatasetFile:
        safe_filename = PurePosixPath(filename.replace("\\", "/")).name
        file_format = DatasetFileFormat(PurePosixPath(safe_filename).suffix.lower())
        file = DatasetFile(
            filename=safe_filename,
            format=file_format,
            size_bytes=len(content),
        )
        self._bucket().upload(
            self._object_path(owner, file),
            content,
            file_options={
                "content-type": _FORMAT_CONTENT_TYPES[file_format],
                "upsert": "false",
            },
        )
        return file

    def get_file_by_id(self, owner: User, file_id: UUID) -> DatasetFile | None:
        for item in self._list_objects(owner):
            name = item.get("name")
            if not isinstance(name, str) or not name.startswith(f"{file_id.hex}_"):
                continue

            filename = name[len(file_id.hex) + 1 :]
            suffix = PurePosixPath(filename).suffix.lower()
            try:
                file_format = DatasetFileFormat(suffix)
            except ValueError:
                continue

            metadata = item.get("metadata")
            size_bytes = metadata.get("size") if isinstance(metadata, dict) else None
            return DatasetFile(
                id=file_id,
                filename=filename,
                format=file_format,
                size_bytes=size_bytes if isinstance(size_bytes, int) else None,
            )
        return None

    def download_file(self, owner: User, file_id: UUID) -> bytes | None:
        file = self.get_file_by_id(owner, file_id)
        if file is None:
            return None
        return bytes(self._bucket().download(self._object_path(owner, file)))

    def list_files(self, owner: User) -> list[DatasetFile]:
        files: list[DatasetFile] = []
        seen_ids: set[UUID] = set()

        for item in self._list_objects(owner):
            name = item.get("name")
            if not isinstance(name, str) or "_" not in name:
                continue
            id_part, filename = name.split("_", 1)
            try:
                file_id = UUID(hex=id_part)
                file_format = DatasetFileFormat(PurePosixPath(filename).suffix.lower())
            except ValueError:
                continue
            if file_id in seen_ids:
                continue

            metadata = item.get("metadata")
            size_bytes = metadata.get("size") if isinstance(metadata, dict) else None
            files.append(
                DatasetFile(
                    id=file_id,
                    filename=filename,
                    format=file_format,
                    size_bytes=size_bytes if isinstance(size_bytes, int) else None,
                )
            )
            seen_ids.add(file_id)

        return files

    def delete_file(self, owner: User, file_id: UUID) -> bool:
        file = self.get_file_by_id(owner, file_id)
        if file is None:
            return False
        self._bucket().remove([self._object_path(owner, file)])
        return True

    def _object_path(self, owner: User, file: DatasetFile) -> str:
        return f"{owner.id}/{file.id.hex}_{file.filename}"

    def _list_objects(self, owner: User) -> list[dict[str, Any]]:
        bucket = self._bucket()
        objects: list[dict[str, Any]] = []
        offset = 0

        while True:
            page = bucket.list(
                str(owner.id),
                {"limit": _PAGE_SIZE, "offset": offset},
            )
            objects.extend(item for item in page if isinstance(item, dict))
            if len(page) < _PAGE_SIZE:
                return objects
            offset += _PAGE_SIZE

    def _bucket(self) -> Any:
        if self._client is None:
            config = SupabaseConfig.from_env()
            from supabase import create_client

            self._client = create_client(config.url, config.secret_key)
            self._bucket_name = self._bucket_name or config.storage_bucket
        elif self._bucket_name is None:
            self._bucket_name = SupabaseConfig.from_env().storage_bucket

        return self._client.storage.from_(self._bucket_name)
