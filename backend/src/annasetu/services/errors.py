"""Errors a use case raises; REST handlers map them to the api.md §1 error shape."""

from collections.abc import Mapping
from typing import Any


def validation_failed(fields: list[Any], status: int = 400) -> "ServiceError":
    """`VALIDATION_FAILED` with `details.fields` ([{field, code}]); Field objects or dicts."""
    rows = [f.to_dict() if hasattr(f, "to_dict") else dict(f) for f in fields]
    return ServiceError(status, "VALIDATION_FAILED", "Check the fields", {"fields": rows})


class ServiceError(Exception):
    """Maps to the API error shape (api.md §1)."""

    def __init__(
        self, status: int, code: str, message: str, details: Mapping[str, Any] | None = None
    ):
        super().__init__(message)
        self.status = status
        self.code = code
        self.details = dict(details or {})
