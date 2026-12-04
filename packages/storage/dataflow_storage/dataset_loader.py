"""Carregamento de datasets em formatos tabulares suportados."""

from io import BytesIO
from pathlib import Path
from uuid import UUID

import polars as pl
from dataflow_domain import FileRepository, User


class DatasetLoader:
    """Lê arquivos de dados para um DataFrame Polars a partir de um caminho informado."""

    def __init__(
        self,
        file_repository: FileRepository | None = None,
        owner: User | None = None,
    ) -> None:
        self._file_repository = file_repository
        self._owner = owner

    def load(self, source: str) -> pl.DataFrame:
        """Carrega um dataset local ou uma referência Supabase."""
        if source.startswith("supabase://"):
            return self._load_remote(source.removeprefix("supabase://"))

        path = Path(source)

        if not path.exists():
            raise FileNotFoundError(f"Dataset not found: {path}")

        match path.suffix.lower():
            case ".csv":
                return pl.read_csv(path)

            case ".xlsx":
                return pl.read_excel(path)

            case ".parquet":
                return pl.read_parquet(path)

            case suffix:
                raise ValueError(f"Unsupported dataset format: {suffix}")

    def _load_remote(self, file_id_text: str) -> pl.DataFrame:
        if self._file_repository is None or self._owner is None:
            raise RuntimeError("Supabase dataset loading requires an owner and file repository.")

        try:
            file_id = UUID(file_id_text)
        except ValueError as exc:
            raise ValueError("Invalid Supabase dataset reference.") from exc

        file = self._file_repository.get_file_by_id(self._owner, file_id)
        if file is None:
            raise FileNotFoundError(f"Dataset not found: {file_id}")

        content = self._file_repository.download_file(self._owner, file_id)
        if content is None:
            raise FileNotFoundError(f"Dataset not found: {file_id}")

        stream = BytesIO(content)
        match file.format.value:
            case ".csv":
                return pl.read_csv(stream)

            case ".xlsx":
                return pl.read_excel(stream)

            case ".parquet":
                return pl.read_parquet(stream)

            case suffix:
                raise ValueError(f"Unsupported dataset format: {suffix}")
