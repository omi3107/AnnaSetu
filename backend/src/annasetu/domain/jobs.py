"""Jobs: lifecycle, Share progress and Claim rules (jobs-tracking spec, D75, D88, D89).

Pure: no AWS. Handlers apply a Claim with one conditional write on the Share's
`platesUnclaimed` (D88); this module only says whether the amount is valid.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from types import MappingProxyType
from typing import Any

from annasetu.config.loader import VersionedConfig
from annasetu.domain.decision import MAX_REASON_CHARS
from annasetu.domain.meal_service import IST
from annasetu.domain.safety import Reason

ASSIGNED, PICKED_UP, HANDED_OVER = "ASSIGNED", "PICKED_UP", "HANDED_OVER"
DELIVERED, REJECTED_AT_PICKUP = "DELIVERED", "REJECTED_AT_PICKUP"
DISCARDED, CANCELLED = "DISCARDED", "CANCELLED"

JOB_TRANSITIONS: Mapping[str, frozenset[str]] = MappingProxyType(
    {
        ASSIGNED: frozenset({PICKED_UP, REJECTED_AT_PICKUP, CANCELLED}),
        PICKED_UP: frozenset({HANDED_OVER, DISCARDED}),
        HANDED_OVER: frozenset({DELIVERED, DISCARDED}),
    }
)
ENDED_JOB_STATES = frozenset({DELIVERED, REJECTED_AT_PICKUP, DISCARDED, CANCELLED})
ACTIVE_JOB_STATES = frozenset({ASSIGNED, PICKED_UP, HANDED_OVER})
# States reached only after the food left the Donor.
_PICKED_STATES = frozenset({PICKED_UP, HANDED_OVER, DELIVERED, DISCARDED})


class JobRulesError(ValueError):
    pass


class InvalidTransition(ValueError):
    code = "INVALID_TRANSITION"


class ClaimError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class JobRules:
    version: str
    min_claim_plates: int
    realert_every: timedelta
    realert_fraction: float
    realert_floor: timedelta
    arrival_every: timedelta
    tracking_stale: timedelta
    handover_remind_after: timedelta
    outcome_reminder_hour: int

    @classmethod
    def from_config(cls, cfg: VersionedConfig) -> "JobRules":
        d = cfg.data
        try:
            realert = d["realert"]
            return cls(
                version=cfg.version,
                min_claim_plates=int(d["minClaimPlates"]),
                realert_every=timedelta(minutes=int(realert["everyMinutes"])),
                realert_fraction=float(realert["fractionOfTimeLeft"]),
                realert_floor=timedelta(minutes=int(realert["floorMinutes"])),
                arrival_every=timedelta(minutes=int(d["arrivalRecomputeMinutes"])),
                tracking_stale=timedelta(seconds=int(d["trackingStaleSeconds"])),
                handover_remind_after=timedelta(minutes=int(d["handoverReminderMinutes"])),
                outcome_reminder_hour=int(d["outcomeReminderHourIst"]),
            )
        except (KeyError, TypeError, ValueError) as e:
            raise JobRulesError(f"Job Rules {cfg.version}: missing or bad field ({e})") from e


def job_transition(state: str, new: str) -> str:
    """Allowed next state (D75); terminal states never reopen."""
    if new not in JOB_TRANSITIONS.get(state, frozenset()):
        raise InvalidTransition(f"Job cannot go from {state} to {new}")
    return new


@dataclass(frozen=True)
class ShareProgress:
    claimed: int
    picked_up: int
    delivered: int
    unclaimed: int
    volunteers: int
    completed: bool


def _actual(job: Mapping[str, Any]) -> int:
    actual = job.get("platesActual")
    return int(job["plates"] if actual is None else actual)


def share_progress(share: Mapping[str, Any], jobs: Sequence[Mapping[str, Any]]) -> ShareProgress:
    """Plates claimed / picked up / delivered; Completed once fully claimed and every Job ended."""
    live = [j for j in jobs if j["state"] != CANCELLED]
    claimed = sum(int(j["plates"]) for j in live)
    unclaimed = max(int(share.get("platesAccepted") or 0) - claimed, 0)
    return ShareProgress(
        claimed=claimed,
        picked_up=sum(_actual(j) for j in live if j["state"] in _PICKED_STATES),
        delivered=sum(_actual(j) for j in live if j["state"] == DELIVERED),
        unclaimed=unclaimed,
        volunteers=len(live),
        completed=bool(live)
        and unclaimed == 0
        and all(j["state"] in ENDED_JOB_STATES for j in live),
    )


def claim(unclaimed: int, plates: int, rules: JobRules) -> int:
    """Validated Claim amount: min `min_claim_plates` unless fewer left, then all (D88)."""
    if plates <= 0:
        raise ClaimError("VALIDATION_FAILED", "Claim at least 1 Plate")
    if unclaimed <= 0 or plates > unclaimed:
        raise ClaimError("PLATES_ALREADY_CLAIMED", "Someone took these Plates")
    if unclaimed < rules.min_claim_plates:
        if plates != unclaimed:
            raise ClaimError(
                "VALIDATION_FAILED", f"Only {unclaimed} Plates left: claim all of them"
            )
    elif plates < rules.min_claim_plates:
        raise ClaimError("VALIDATION_FAILED", f"Claim at least {rules.min_claim_plates} Plates")
    return plates


def realert_wait(now: datetime, safe_until: datetime, rules: JobRules) -> timedelta:
    """min(every, fraction of time left to Safe-until), never under the floor (D89)."""
    left = max(safe_until - now, timedelta(0))
    wait = min(rules.realert_every, left * rules.realert_fraction)
    return timedelta(seconds=int(max(wait, rules.realert_floor).total_seconds()))


# --- Live Tracking (D27, D87, D89) ------------------------------------------------------

PICKUP_LEG, DELIVERY_LEG = "PICKUP", "DELIVERY"
_WATCHERS = {
    PICKUP_LEG: frozenset({"DONOR", "VOLUNTEER", "ORG_ADMIN", "PLATFORM_ADMIN"}),
    DELIVERY_LEG: frozenset({"SITE_INCHARGE", "VOLUNTEER", "ORG_ADMIN", "PLATFORM_ADMIN"}),
}


def tracking_leg(job: Mapping[str, Any]) -> str | None:
    """Pickup leg after Start trip; delivery leg once Picked Up; off from Hand-over (D89)."""
    if job["state"] == ASSIGNED and job.get("tripStartedAt"):
        return PICKUP_LEG
    if job["state"] == PICKED_UP:
        return DELIVERY_LEG
    return None


def may_watch(role: str, leg: str | None) -> bool:
    """Donor sees the pickup leg, Site In-charge the delivery leg; Org and Platform Admin
    both (D27). Ownership of the Job is checked separately."""
    return leg is not None and role in _WATCHERS[leg]


def arrival_due(last: datetime | None, now: datetime, rules: JobRules) -> bool:
    """Expected Arrival is recomputed at most every `arrival_every` (D87)."""
    return last is None or now - last >= rules.arrival_every


def arrival_caution(expected: datetime, safe_until: datetime, serve_buffer: timedelta) -> bool:
    """Arriving after Safe-until − serve buffer is a Caution for everyone on the Listing (D87)."""
    return expected > safe_until - serve_buffer


# --- Pickup Checklist (D89) ------------------------------------------------------------

CHECKLIST_ITEMS = ("looksOk", "smellsOk", "containersClean", "dietsApart", "fssaiLabel")
CHECK_FAILED = "PICKUP_CHECK_FAILED"


class ChecklistError(ValueError):
    code = "VALIDATION_FAILED"


def evaluate_checklist(answers: Mapping[str, Any]) -> list[Reason]:
    """One Reason per "No" (Caution). Never blocks: the Volunteer still decides (D6, D89)."""
    missing = [k for k in CHECKLIST_ITEMS if not isinstance(answers.get(k), bool)]
    if missing:
        raise ChecklistError(f"Answer Yes or No for {', '.join(missing)}")
    return [
        Reason(CHECK_FAILED, MappingProxyType({"item": k}))
        for k in CHECKLIST_ITEMS
        if not answers[k]
    ]


# --- Split duty for an Indivisible Dish (D74, D79, D89) --------------------------------

_PLACED = frozenset({"ACCEPTED", "COMPLETED"})


@dataclass(frozen=True)
class SplitDuty:
    applies: bool  # an Indivisible Dish goes to 2+ placed Shares
    duty: bool  # this Job must upload Split Proof before Picked Up
    dish_ids: tuple[str, ...]
    ratios: Mapping[str, Mapping[str, float]]  # shareId → dishId → part of the whole
    my_ratios: Mapping[str, float]
    done_by: str | None  # Job that recorded the proof (or a cannot-photograph Reason)


def split_duty(
    dishes: Sequence[Mapping[str, Any]],
    shares: Sequence[Mapping[str, Any]],
    jobs: Sequence[Mapping[str, Any]],
    job_id: str,
) -> SplitDuty:
    """The first Volunteer at pickup divides each Indivisible Dish by its Share ratios and
    records proof; until then any Job of the Listing may be first."""
    indivisible = {str(d["dishId"]) for d in dishes if d.get("indivisible")}
    placed = [s for s in shares if s.get("state") in _PLACED]
    ratios: dict[str, dict[str, float]] = {}
    for s in placed:
        for d in s.get("dishes") or ():
            if d["dishId"] in indivisible:
                ratios.setdefault(s["shareId"], {})[d["dishId"]] = float(d.get("ratio") or 0)
    split_dishes = tuple(
        sorted(d for d in indivisible if sum(d in r for r in ratios.values()) >= 2)
    )
    applies = bool(split_dishes)
    done_by = next(
        (j["jobId"] for j in jobs if j.get("splitProofKey") or j.get("cannotPhotographReason")),
        None,
    )
    me = next((j for j in jobs if j["jobId"] == job_id), None)
    mine = ratios.get(me["shareId"], {}) if me else {}
    return SplitDuty(
        applies=applies,
        duty=applies and done_by is None,
        dish_ids=split_dishes,
        ratios={sid: {d: r[d] for d in split_dishes if d in r} for sid, r in ratios.items()}
        if applies
        else {},
        my_ratios={d: mine[d] for d in split_dishes if d in mine},
        done_by=done_by if applies else None,
    )


# --- Delivery and Site Outcome (D46, D53, D89) -----------------------------------------

SERVED, PARTLY_SERVED, OUTCOME_DISCARDED = "SERVED", "PARTLY_SERVED", "DISCARDED"
SITE_OUTCOMES = (SERVED, PARTLY_SERVED, OUTCOME_DISCARDED)
MAX_OUTCOME_REMINDERS = 2  # outcome_reminder_times returns at most this many


class OutcomeError(ValueError):
    def __init__(self, field: str, code: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.code = code


@dataclass(frozen=True)
class SiteOutcome:
    outcome: str
    plates_served: int
    plates_discarded: int
    reason: str | None


def site_outcome(body: Mapping[str, Any], plates: int) -> SiteOutcome:
    """Served / partly served / Discarded for a Delivered Job's `plates`. Anything short of
    all served needs a Reason. Only this counts as Served, never Delivery alone (D53)."""
    outcome = body.get("outcome")
    if outcome not in SITE_OUTCOMES:
        raise OutcomeError("outcome", "UNKNOWN_VALUE", f"outcome must be one of {SITE_OUTCOMES}")
    reason = str(body.get("reason") or "").strip()[:MAX_REASON_CHARS] or None
    if outcome == SERVED:
        return SiteOutcome(SERVED, plates, 0, reason)
    if reason is None:
        raise OutcomeError("reason", "REASON_REQUIRED", "Say why not everything was served")
    if outcome == OUTCOME_DISCARDED:
        return SiteOutcome(OUTCOME_DISCARDED, 0, plates, reason)
    served = body.get("platesServed")
    if isinstance(served, bool) or not isinstance(served, int) or not 1 <= served < plates:
        raise OutcomeError("platesServed", "OUT_OF_RANGE", f"platesServed must be 1–{plates - 1}")
    return SiteOutcome(PARTLY_SERVED, served, plates - served, reason)


def outcome_reminder_times(
    delivered_at: datetime, safe_until: datetime, rules: JobRules
) -> list[datetime]:
    """Site Outcome reminders (criterion 16): at Safe-until if still ahead, and at
    09:00 IST on the day after Delivery (India date)."""
    next_day = delivered_at.astimezone(IST).date() + timedelta(days=1)
    morning = datetime.combine(next_day, time(rules.outcome_reminder_hour), IST)
    times = [safe_until] if safe_until > delivered_at else []
    return sorted([*times, morning.astimezone(delivered_at.tzinfo)])
