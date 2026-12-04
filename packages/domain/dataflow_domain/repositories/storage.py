from typing import Protocol
from uuid import UUID

from ..file import DatasetFile
from ..user import User


class FileRepository(Protocol):
    def save_file(self, owner: User, filename: str, content: bytes) -> DatasetFile:
        ...

    def get_file_by_id(self, owner: User, file_id: UUID) -> DatasetFile | None:
        ...

    def download_file(self, owner: User, file_id: UUID) -> bytes | None:
        ...

    def list_files(self, owner: User) -> list[DatasetFile]:
        ...

    def delete_file(self, owner: User, file_id: UUID) -> bool:
        ...