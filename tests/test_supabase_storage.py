from uuid import uuid4

from dataflow_domain import User
from dataflow_storage import DatasetLoader, SupabaseFileRepository


class MemoryBucket:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, dict[str, str]]] = {}

    def upload(self, path: str, content: bytes, file_options: dict[str, str]) -> None:
        self.objects[path] = (content, file_options)

    def list(self, prefix: str, options: dict[str, int]) -> list[dict]:
        marker = f"{prefix}/"
        objects = [
            {
                "name": path.removeprefix(marker),
                "metadata": {"size": len(content)},
            }
            for path, (content, _) in self.objects.items()
            if path.startswith(marker)
        ]
        start = options["offset"]
        return objects[start : start + options["limit"]]

    def download(self, path: str) -> bytes:
        return self.objects[path][0]

    def remove(self, paths: list[str]) -> None:
        for path in paths:
            self.objects.pop(path, None)


class MemoryStorage:
    def __init__(self, bucket: MemoryBucket) -> None:
        self.bucket = bucket

    def from_(self, _bucket_name: str) -> MemoryBucket:
        return self.bucket


class MemorySupabaseClient:
    def __init__(self, bucket: MemoryBucket) -> None:
        self.storage = MemoryStorage(bucket)


def test_supabase_file_repository_scopes_files_to_owner() -> None:
    bucket = MemoryBucket()
    repository = SupabaseFileRepository(
        client=MemorySupabaseClient(bucket),
        bucket_name="datasets",
    )
    owner = User(username="owner", email="owner@example.com", password="secret", id=uuid4())
    other_user = User(username="other", email="other@example.com", password="secret", id=uuid4())

    file = repository.save_file(owner, "../monthly.csv", b"month,total\nJan,12\n")

    assert file.filename == "monthly.csv"
    assert repository.get_file_by_id(owner, file.id) == file
    assert repository.download_file(owner, file.id) == b"month,total\nJan,12\n"
    assert repository.get_file_by_id(other_user, file.id) is None
    assert repository.list_files(owner) == [file]
    dataframe = DatasetLoader(file_repository=repository, owner=owner).load(
        f"supabase://{file.id}"
    )
    assert dataframe.to_dicts() == [{"month": "Jan", "total": 12}]
    assert repository.delete_file(other_user, file.id) is False
    assert repository.delete_file(owner, file.id) is True
    assert repository.get_file_by_id(owner, file.id) is None
