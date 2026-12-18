"""Each role's joining path and its checks (D13, D15, D20, D45, D70, D76, D91).

Pure validators: they return field errors, never raise. Donor Types and the
current terms version come from config, so adding a type is a data edit.
The licence check is format only (Stubbed, D15, D70).
"""

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from annasetu.config.loader import VersionedConfig
from annasetu.domain.permissions import Membership

_FSSAI = re.compile(r"[12][0-9]{13}")
LICENCE_RULES = ("OWN", "CATERER", "OWN_OR_CATERER")


def fssai_format_ok(number: Any) -> bool:
    """14 digits; first digit 1 (licence) or 2 (registration) (D13)."""
    return isinstance(number, str) and _FSSAI.fullmatch(number) is not None


@dataclass(frozen=True)
class Field:
    """One field error; the UI shows text by code (i18n)."""

    field: str
    code: str

    def to_dict(self) -> dict[str, str]:
        return {"field": self.field, "code": self.code}


@dataclass(frozen=True)
class DonorTypes:
    """Donor Type code → licence rule (D45, D70)."""

    version: str
    licence_rules: Mapping[str, str]

    @property
    def codes(self) -> tuple[str, ...]:
        return tuple(self.licence_rules)

    @classmethod
    def from_config(cls, config: VersionedConfig) -> "DonorTypes":
        rules = {t["code"]: t["licence"] for t in config.data["donorTypes"]}
        bad = {c: r for c, r in rules.items() if r not in LICENCE_RULES}
        if not rules or bad:
            raise ValueError(f"{config.version}: bad Donor Types {bad or 'none'}")
        return cls(version=config.version, licence_rules=rules)


@dataclass(frozen=True)
class DonorSignUp:
    donor_type: str
    business_name: str
    fssai_number: str | None
    licensed_caterer: Mapping[str, Any] | None  # {name, fssaiNumber}
    pickup_address: Mapping[str, Any] | None  # {text, lat, lng, area, city}
    terms_version: str


def validate_donor_signup(s: DonorSignUp, types: DonorTypes, current_terms: str) -> list[Field]:
    errors: list[Field] = []
    rule = types.licence_rules.get(s.donor_type)
    if rule is None:
        errors.append(Field("donorType", "UNKNOWN_DONOR_TYPE"))
    else:
        errors += _licence_errors(rule, s.fssai_number, s.licensed_caterer)
    if not (s.business_name or "").strip():
        errors.append(Field("businessName", "REQUIRED"))
    errors += _address_errors(s.pickup_address)
    if s.terms_version != current_terms:
        errors.append(Field("termsVersion", "TERMS_NOT_CURRENT"))
    return errors


def _licence_errors(rule: str, own: str | None, caterer: Mapping[str, Any] | None) -> list[Field]:
    if rule == "CATERER":
        if not caterer:
            return [Field("licensedCaterer", "LICENSED_CATERER_REQUIRED")]
        return caterer_errors(caterer)
    if own:
        return [] if fssai_format_ok(own) else [Field("fssaiNumber", "FSSAI_FORMAT_INVALID")]
    if rule == "OWN_OR_CATERER" and caterer:
        return caterer_errors(caterer)
    return [Field("fssaiNumber", "FSSAI_REQUIRED")]


def caterer_errors(caterer: Mapping[str, Any], prefix: str = "licensedCaterer") -> list[Field]:
    """Licensed Caterer `{name, fssaiNumber}`: name given, number format ok (D15, D70)."""
    errors = []
    if not str(caterer.get("name") or "").strip():
        errors.append(Field(f"{prefix}.name", "REQUIRED"))
    if not fssai_format_ok(caterer.get("fssaiNumber")):
        errors.append(Field(f"{prefix}.fssaiNumber", "FSSAI_FORMAT_INVALID"))
    return errors


def _address_errors(address: Mapping[str, Any] | None) -> list[Field]:
    if not address or not all(
        address.get(k) not in (None, "") for k in ("text", "lat", "lng", "area", "city")
    ):
        return [Field("pickupAddress", "REQUIRED")]
    lat, lng = address["lat"], address["lng"]
    numeric = all(isinstance(v, int | float) and not isinstance(v, bool) for v in (lat, lng))
    if not numeric or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return [Field("pickupAddress", "OUT_OF_RANGE")]
    return []


def validate_volunteer(
    *, vehicle: str, capacity_plates: Any, vehicles: Collection[str]
) -> list[Field]:
    errors = []
    if vehicle not in vehicles:
        errors.append(Field("vehicle", "UNKNOWN_VEHICLE"))
    if (
        isinstance(capacity_plates, bool)
        or not isinstance(capacity_plates, int)
        or capacity_plates <= 0
    ):
        errors.append(Field("capacityPlates", "OUT_OF_RANGE"))
    return errors


def validate_site_incharge(
    *, name: str | None, phone: str | None, email: str | None
) -> list[Field]:
    errors = []
    if not (name or "").strip():
        errors.append(Field("name", "REQUIRED"))
    if not (phone or "").strip() and not (email or "").strip():
        errors.append(Field("contact", "REQUIRED"))
    return errors


def onboarding_needed(m: Membership, *, training_completed: bool | None = None) -> bool:
    """INVITED roles finish their details first; a Volunteer also needs training (D20)."""
    if m.status == "INVITED":
        return True
    return m.role == "VOLUNTEER" and training_completed is False


def terms_acceptance_needed(accepted: str | None, *, current: str) -> bool:
    """A new terms version must be accepted before the next listing (D91)."""
    return accepted != current
