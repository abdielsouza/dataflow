import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TursoConfig:
    database_url: str
    auth_token: str

    @classmethod
    def from_env(cls) -> TursoConfig:
        database_url = os.getenv("TURSO_DATABASE_URL")
        auth_token = os.getenv("TURSO_AUTH_TOKEN")

        if not database_url or not auth_token:
            raise RuntimeError(
                "TURSO_DATABASE_URL and TURSO_AUTH_TOKEN "
                "must be configured."
            )

        return cls(
            database_url=database_url,
            auth_token=auth_token,
        )


@dataclass(frozen=True)
class SupabaseConfig:
    url: str
    secret_key: str
    storage_bucket: str

    @classmethod
    def from_env(cls) -> SupabaseConfig:
        from dotenv import load_dotenv

        load_dotenv(Path(__file__).parent.parent / ".env")
        load_dotenv()

        url = os.getenv("SUPABASE_URL")
        secret_key = (
            os.getenv("SUPABASE_SECRET_KEY")
            or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        )
        storage_bucket = os.getenv("SUPABASE_STORAGE_BUCKET", "datasets").strip()

        if not url or not secret_key:
            raise RuntimeError(
                "SUPABASE_URL and SUPABASE_SECRET_KEY (or "
                "SUPABASE_SERVICE_ROLE_KEY) must be configured."
            )
        if not storage_bucket:
            raise RuntimeError("SUPABASE_STORAGE_BUCKET must not be empty.")

        return cls(
            url=url,
            secret_key=secret_key,
            storage_bucket=storage_bucket,
        )