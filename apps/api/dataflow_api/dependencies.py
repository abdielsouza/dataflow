"""Dependências compartilhadas da API de execução."""
from functools import lru_cache
import os

from dataflow_domain import FileRepository, User, UserRepository
from dataflow_execution import ExecutionEngine
from dataflow_storage import (
    DatasetLoader,
    SupabaseFileRepository,
    TursoAnalysisRepository,
    TursoUserRepository,
)
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from dotenv import load_dotenv

from .security import PasswordHandler, TokenHandler
from .services import AuthService, ExecutionService, UserService

_password_handler = PasswordHandler()
_bearer_scheme = HTTPBearer(auto_error=False)

@lru_cache
def get_user_repository():
    return TursoUserRepository()


@lru_cache
def get_analysis_repository():
    return TursoAnalysisRepository()


@lru_cache
def get_dataset_file_repository() -> FileRepository:
    return SupabaseFileRepository(bucket_name="Dataset Files")


@lru_cache
def get_generated_artifacts_repository() -> FileRepository:
    return SupabaseFileRepository(bucket_name="Generated Artifacts")


def get_password_handler():
    return _password_handler


def get_token_handler():
    load_dotenv()

    if secret := os.environ.get("JWT_SECRET_KEY"):
        return TokenHandler(secret_key=secret)
    else:
        raise RuntimeError("'JWT_SECRET_KEY' is not configured.")


def get_auth_service() -> AuthService:
    return AuthService(
        repo=get_user_repository(),
        password_handler=get_password_handler(),
    )


def get_user_service() -> UserService:
    return UserService(
        repo=get_user_repository(),
        password_handler=get_password_handler(),
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    token_handler: TokenHandler = Depends(get_token_handler),
    user_repo: UserRepository = Depends(get_user_repository)
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = token_handler.verify_access_token(credentials.credentials)
    
    except (InvalidTokenError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    user = user_repo.get_by_id(user_id)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def get_execution_service(
    user: User = Depends(get_current_user),
    file_repository: FileRepository = Depends(get_dataset_file_repository),
) -> ExecutionService:
    """Cria serviço de execução com acesso aos datasets do usuário autenticado."""
    loader = DatasetLoader(
        file_repository=file_repository,
        owner=user,
    )
    return ExecutionService(ExecutionEngine(dataset_loader=loader))
