"""Convert between Python values and DynamoDB's attribute-value JSON."""

from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from boto3.dynamodb.types import TypeDeserializer, TypeSerializer

_ser = TypeSerializer()
_de = TypeDeserializer()


def _prepare(value: Any) -> Any:
    """DynamoDB has no float type: send floats as exact decimals."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, Mapping):
        return {k: _prepare(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_prepare(v) for v in value]
    return value


def to_attr(value: Any) -> dict[str, Any]:
    return _ser.serialize(_prepare(value))


def to_item(values: Mapping[str, Any]) -> dict[str, Any]:
    """Serialize an item, leaving out None values (absent, not null; api.md §1)."""
    return {k: to_attr(v) for k, v in values.items() if v is not None}


def from_item(item: Mapping[str, Any]) -> dict[str, Any]:
    return {k: _de.deserialize(v) for k, v in item.items()}
