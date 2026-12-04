from pathlib import Path
from uuid import UUID

import dataflow_api.routers.datasets as datasets_router
import pytest
from dataflow_api.dependencies import get_current_user, get_file_repository
from dataflow_api.main import create_app
from dataflow_api.routers.datasets import _owned_source
from dataflow_domain import DatasetFile, DatasetFileFormat, User
from fastapi import HTTPException
from fastapi.testclient import TestClient


class MemoryFileRepository:
    def __init__(self) -> None:
        self.files: dict[UUID, tuple[UUID, DatasetFile, bytes]] = {}

    def save_file(self, owner: User, filename: str, content: bytes) -> DatasetFile:
        file = DatasetFile(
            filename=filename,
            format=DatasetFileFormat(Path(filename).suffix.lower()),
            size_bytes=len(content),
        )
        self.files[file.id] = (owner.id, file, content)
        return file

    def get_file_by_id(self, owner: User, file_id: UUID) -> DatasetFile | None:
        stored = self.files.get(file_id)
        return stored[1] if stored is not None and stored[0] == owner.id else None

    def download_file(self, owner: User, file_id: UUID) -> bytes | None:
        stored = self.files.get(file_id)
        return stored[2] if stored is not None and stored[0] == owner.id else None

    def list_files(self, owner: User) -> list[DatasetFile]:
        return [file for owner_id, file, _ in self.files.values() if owner_id == owner.id]

    def delete_file(self, owner: User, file_id: UUID) -> bool:
        stored = self.files.get(file_id)
        if stored is None or stored[0] != owner.id:
            return False
        del self.files[file_id]
        return True


def test_dataset_source_is_limited_to_own_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATAFLOW_DATA_DIR", str(tmp_path / "datasets"))
    user_dir = tmp_path / "datasets" / "user-1"
    user_dir.mkdir(parents=True)
    dataset = user_dir / "sample.csv"
    dataset.write_text("name,value\nalpha,1\n", encoding="utf-8")

    assert _owned_source(str(dataset), "user-1") == dataset.resolve()

    with pytest.raises(HTTPException) as exc:
        _owned_source(str(dataset), "user-2")
    assert exc.value.status_code == 403


def test_dataset_source_rejects_unsupported_extension(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATAFLOW_DATA_DIR", str(tmp_path / "datasets"))
    user_dir = tmp_path / "datasets" / "user-1"
    user_dir.mkdir(parents=True)
    dataset = user_dir / "sample.json"
    dataset.write_text("{}", encoding="utf-8")

    with pytest.raises(HTTPException) as exc:
        _owned_source(str(dataset), "user-1")
    assert exc.value.status_code == 422


def test_dataset_upload_cors_allows_filename_header(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATAFLOW_CORS_ORIGINS", "http://localhost:5173")
    client = TestClient(create_app())

    response = client.options(
        "/datasets/upload",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type,x-filename",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "x-filename" in response.headers["access-control-allow-headers"].lower()


def test_dataset_upload_accepts_files_larger_than_20_mib(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        datasets_router,
        "_preview_content",
        lambda _content, _suffix: {"columns": [], "rows": [], "preview_row_count": 0},
    )
    app = create_app()
    repository = MemoryFileRepository()
    user = User(
        username="test-user",
        email="test@example.com",
        password="secret",
    )
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_file_repository] = lambda: repository
    app.dependency_overrides[get_current_user] = lambda: User(
        username="test-user",
        email="test@example.com",
        password="not-used",
    )
    payload = b"x" * (20 * 1024 * 1024 + 1)

    response = TestClient(app).post(
        "/datasets/upload",
        headers={"X-Filename": "large.csv", "Content-Type": "application/octet-stream"},
        content=payload,
    )

    assert response.status_code == 201
    assert response.json()["size_bytes"] == len(payload)
    file_id = UUID(response.json()["id"])
    assert response.json()["source"] == f"supabase://{file_id}"
    assert repository.files[file_id][2] == payload


def test_dataset_api_manages_files_for_the_authenticated_owner() -> None:
    user = User(
        username="test-user",
        email="test@example.com",
        password="secret",
    )
    repository = MemoryFileRepository()
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_file_repository] = lambda: repository
    client = TestClient(app)

    upload = client.post(
        "/datasets/upload",
        headers={"X-Filename": "report.csv"},
        content=b"name,value\nalpha,1\n",
    )
    assert upload.status_code == 201
    file_id = UUID(upload.json()["id"])

    assert client.get("/datasets").json()[0]["id"] == str(file_id)
    assert client.get(f"/datasets/{file_id}").status_code == 200
    downloaded = client.get(f"/datasets/{file_id}/download")
    assert downloaded.status_code == 200
    assert downloaded.content == b"name,value\nalpha,1\n"

    preview = client.post(
        "/datasets/preview",
        json={"source": f"supabase://{file_id}"},
    )
    assert preview.status_code == 200
    assert preview.json()["source"] == f"supabase://{file_id}"

    assert client.delete(f"/datasets/{file_id}").status_code == 204
    assert client.get(f"/datasets/{file_id}").status_code == 404


def test_dataset_api_does_not_expose_files_owned_by_other_users() -> None:
    repository = MemoryFileRepository()
    owner = User(username="owner", email="owner@example.com", password="secret")
    other_user = User(username="other", email="other@example.com", password="secret")
    file = repository.save_file(owner, "private.csv", b"a\n1\n")
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: other_user
    app.dependency_overrides[get_file_repository] = lambda: repository

    response = TestClient(app).get(f"/datasets/{file.id}")

    assert response.status_code == 404
