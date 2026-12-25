"""Endpoints de execução de análises via API HTTP."""

from dataflow_domain import FileRepository, User
from fastapi import Depends, HTTPException

from ..dependencies import (
    get_current_user,
    get_execution_service,
    get_dataset_file_repository,
)
from ..schemas import ExecutionRequest, ExecutionResponse
from ..services import ExecutionService
from .base import AbstractRouter
from .datasets import _owned_source, _supabase_file_id


class ExecutionRouter(AbstractRouter):
    """Expõe operações para iniciar e monitorar execuções de análise."""

    prefix = "/executions"
    tags = ("executions",)

    def _register_routes(self):
        """Registra a rota de criação de execução da análise."""
        self.router.add_api_route("", self.execute, methods=["POST"], response_model=ExecutionResponse)

    def execute(
        self,
        request: ExecutionRequest,
        service: ExecutionService = Depends(get_execution_service),
        user: User = Depends(get_current_user),
        file_repository: FileRepository = Depends(get_dataset_file_repository),
    ) -> ExecutionResponse:
        """Validate dataset ownership, then execute the requested analysis."""
        file_id = _supabase_file_id(request.analysis.dataset.source)
        if file_id is not None:
            if file_repository.get_file_by_id(user, file_id) is None:
                raise HTTPException(status_code=404, detail="Dataset file not found.")
        else:
            _owned_source(request.analysis.dataset.source, str(user.id))
        analysis = request.to_domain()
        execution = service.execute(analysis)

        return ExecutionResponse.from_domain(execution)