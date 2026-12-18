"""Errors a use case raises; REST handlers map them to the api.md §1 error shape."""

from collections.abc import Mapping
from typing import Any


class ServiceError(Exception):
    """Maps to the API error shape (api.md §1)."""

    def __init__(
        self, status: int, code: str, message: str, details: Mapping[str, Any] | None = None
    ):
        super().__init__(message)
        self.status = status
        self.code = code
        self.details = dict(details or {})
