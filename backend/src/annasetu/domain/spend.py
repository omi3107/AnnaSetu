"""Credit guard rules (D110): daily caps per paid meter and per user, counted per IST day."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo


class SpendLimitReached(Exception):
    """A daily cap is used up; callers fall back (form, text only, straight line)."""

    def __init__(self, meter: str, scope: str = "daily") -> None:
        super().__init__(f"Daily limit reached: {meter} ({scope})")
        self.meter, self.scope = meter, scope


@dataclass(frozen=True)
class SpendLimits:
    version: str
    tz: ZoneInfo
    daily: Mapping[str, int]
    per_user: Mapping[str, int]

    @classmethod
    def from_config(cls, cfg: Any) -> "SpendLimits":
        """`cfg`: a VersionedConfig (`version`, `data`) from config/spend_limits_v*.json."""
        data: Mapping[str, Any] = cfg.data
        caps = {**data.get("daily", {}), **data.get("perUserDaily", {})}
        bad = [k for k, v in caps.items() if not isinstance(v, int) or v < 0]
        if bad:
            raise ValueError(f"Caps must be whole numbers >= 0: {bad}")
        return cls(
            str(cfg.version),
            ZoneInfo(data.get("timezone", "Asia/Kolkata")),
            dict(data.get("daily", {})),
            dict(data.get("perUserDaily", {})),
        )

    def cap(self, meter: str, *, user: str | None = None) -> int:
        """Unknown meter → 0 (refuse): a new paid call must get a cap before it can run."""
        table = self.per_user if user else self.daily
        return int(table.get(meter, 0))

    def day(self, now: datetime) -> str:
        return now.astimezone(self.tz).date().isoformat()

    def key(self, meter: str, now: datetime, *, user: str | None = None) -> str:
        scope = f"USER#{user}#" if user else ""
        return f"SPEND#{scope}{meter}#{self.day(now)}"
