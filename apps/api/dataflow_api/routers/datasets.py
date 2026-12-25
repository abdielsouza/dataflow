"""Upload and preview datasets owned by the authenticated user."""

import os
from io import BytesIO
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote
from uuid import UUID

import polars as pl
from dataflow_domain import DatasetFile, FileRepository, User
from fastapi import Depends, HTTPException, Request, Response
from pydantic import BaseModel
from starlette.responses import StreamingResponse

from ..dependencies import get_current_user, get_dataset_file_repository
from .base import AbstractRouter

MAX_DATASET_BYTES = int(os.getenv("DATAFLOW_MAX_DATASET_BYTES", str(50 * 1024 * 1024)))
ALLOWED_SUFFIXES = {".csv", ".parquet", ".xlsx"}


def _data_root() -> Path:
    return Path(os.getenv("DATAFLOW_DATA_DIR", ".dataflow/datasets")).expanduser().resolve()


def _owned_source(source: str, user_id: str) -> Path:
    root = (_data_root() / str(user_id)).resolve()
    path = Path(source).expanduser().resolve()
    try:
        path.relative_to(root)
    except ValueError:
        raise HTTPException(status_code=403, detail="Dataset source is not accessible.") from None
    if path.suffix.lower() not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=422, detail="Only CSV, Excel, and Parquet datasets are supported.")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Dataset file not found.")
    return path


def _supabase_file_id(source: str) -> UUID | None:
    if not source.startswith("supabase://"):
        return None
    try:
        file_id = UUID(source.removeprefix("supabase://"))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid Supabase dataset reference.") from None
    if source != f"supabase://{file_id}":
        raise HTTPException(status_code=422, detail="Invalid Supabase dataset reference.")
    return file_id


def _preview_content(content: bytes, suffix: str, limit: int = 20) -> dict:
    try:
        stream = BytesIO(content)
        match suffix:
            case ".csv":
                frame = pl.read_csv(stream).head(limit)
            case ".xlsx":
                frame = pl.read_excel(stream).head(limit)
            case ".parquet":
                frame = pl.read_parquet(stream).head(limit)
            case _:
                raise ValueError(f"Unsupported dataset format: {suffix}")
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Unable to read dataset: {exc}") from exc

    return {
        "columns": [{"name": name, "dtype": str(dtype)} for name, dtype in frame.schema.items()],
        "rows": frame.to_dicts(),
        "preview_row_count": frame.height,
    }


def _preview(path: Path, limit: int = 20) -> dict:
    try:
        match path.suffix.lower():
            case ".csv":
                frame = pl.read_csv(path).head(limit)
            case ".xlsx":
                frame = pl.read_excel(path).head(limit)
            case ".parquet":
                frame = pl.read_parquet(path).head(limit)
            case suffix:
                raise ValueError(f"Unsupported dataset format: {suffix}")
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Unable to read dataset: {exc}") from exc

    return {
        "columns": [{"name": name, "dtype": str(dtype)} for name, dtype in frame.schema.items()],
        "rows": frame.to_dicts(),
        "preview_row_count": frame.height,
    }


def _file_response(file: DatasetFile) -> dict:
    return {
        "id": str(file.id),
        "name": file.filename,
        "filename": file.filename,
        "format": file.format.value,
        "source": f"supabase://{file.id}",
        "size_bytes": file.size_bytes,
    }


class DatasetPreviewRequest(BaseModel):
    source: str


class DatasetRouter(AbstractRouter):
    prefix = "/datasets"
    tags = ("datasets",)

    def _register_routes(self):
        self.router.add_api_route("/upload", self.upload, methods=["POST"], status_code=201)
        self.router.add_api_route("/preview", self.preview, methods=["POST"])
        self.router.add_api_route("", self.list_files, methods=["GET"])
        self.router.add_api_route("/{file_id}", self.get_file, methods=["GET"])
        self.router.add_api_route("/{file_id}/download", self.download_file, methods=["GET"])
        self.router.add_api_route("/{file_id}", self.delete_file, methods=["DELETE"], status_code=204)

    async def upload(
        self,
        request: Request,
        user: User = Depends(get_current_user),
        repository: FileRepository = Depends(get_dataset_file_repository),
    ) -> dict:
        filename = unquote(request.headers.get("x-filename", "").strip())
        safe_filename = PurePosixPath(filename.replace("\\", "/")).name
        suffix = PurePosixPath(safe_filename).suffix.lower()
        if not safe_filename or suffix not in ALLOWED_SUFFIXES:
            raise HTTPException(status_code=422, detail="Choose a .csv, .xlsx, or .parquet file.")

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                declared_size = int(content_length)
                if declared_size < 0:
                    raise HTTPException(status_code=400, detail="Invalid Content-Length header.")
                if declared_size > MAX_DATASET_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Dataset exceeds the {MAX_DATASET_BYTES} byte upload limit.",
                    )
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid Content-Length header.") from None

        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > MAX_DATASET_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=f"Dataset exceeds the {MAX_DATASET_BYTES} byte upload limit.",
                )
            content.extend(chunk)
        if not content:
            raise HTTPException(status_code=422, detail="The uploaded file is empty.")

        content_bytes = bytes(content)
        preview = _preview_content(content_bytes, suffix)
        file = repository.save_file(user, safe_filename, content_bytes)
        return {
            **_file_response(file),
            **preview,
        }

    def preview(
        self,
        request: DatasetPreviewRequest,
        user: User = Depends(get_current_user),
        repository: FileRepository = Depends(get_dataset_file_repository),
    ) -> dict:
        file_id = _supabase_file_id(request.source)
        if file_id is not None:
            file = repository.get_file_by_id(user, file_id)
            if file is None:
                raise HTTPException(status_code=404, detail="Dataset file not found.")
            content = repository.download_file(user, file_id)
            if content is None:
                raise HTTPException(status_code=404, detail="Dataset file not found.")
            return {
                **_file_response(file),
                **_preview_content(content, file.format.value),
            }

        path = _owned_source(request.source, str(user.id))
        return {"name": path.name, **_preview(path)}

    def list_files(
        self,
        user: User = Depends(get_current_user),
        repository: FileRepository = Depends(get_dataset_file_repository),
    ) -> list[dict]:
        return [_file_response(file) for file in repository.list_files(user)]

    def get_file(
        self,
        file_id: UUID,
        user: User = Depends(get_current_user),
        repository: FileRepository = Depends(get_dataset_file_repository),
    ) -> dict:
        file = repository.get_file_by_id(user, file_id)
        if file is None:
            raise HTTPException(status_code=404, detail="Dataset file not found.")
        return _file_response(file)

    def download_file(
        self,
        file_id: UUID,
        user: User = Depends(get_current_user),
        repository: FileRepository = Depends(get_dataset_file_repository),
    ) -> Response:
        file = repository.get_file_by_id(user, file_id)
        if file is None:
            raise HTTPException(status_code=404, detail="Dataset file not found.")
        content = repository.download_file(user, file_id)
        if content is None:
            raise HTTPException(status_code=404, detail="Dataset file not found.")

        media_type = {
            ".csv": "text/csv",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".parquet": "application/vnd.apache.parquet",
        }[file.format.value]
        return StreamingResponse(
            iter([content]),
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(file.filename)}"},
        )

    def delete_file(
        self,
        file_id: UUID,
        user: User = Depends(get_current_user),
        repository: FileRepository = Depends(get_dataset_file_repository),
    ) -> Response:
        if not repository.delete_file(user, file_id):
            raise HTTPException(status_code=404, detail="Dataset file not found.")
        return Response(status_code=204)
