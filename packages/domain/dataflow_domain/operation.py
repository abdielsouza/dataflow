"""Abstrações base para operações do domínio analítico."""

from abc import ABC, abstractmethod
from enum import StrEnum


class ComparisonOperator(StrEnum):
    EQUAL               = "eq"
    NOT_EQUAL           = "neq"
    LESS_THAN           = "lt"
    GREATER_THAN        = "gt"
    LESS_OR_EQUAL       = "lte"
    GREATER_OR_EQUAL    = "gte"


class LogicalOperator(StrEnum):
    AND = "and"
    OR  = "or"
    NOT = "not"


class Operation(ABC):
    """Representa uma transformação de dados executável por um motor analítico."""

    @property
    @abstractmethod
    def type(self) -> str:
        """Retorna o identificador da operação no sistema de domínio."""
        ...
