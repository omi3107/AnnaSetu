"""Who may watch a Listing or Job (live updates, reads). Need-to-know (D27).

Pure rules over a small view of the Listing; adapters load the view.
"""

from dataclasses import dataclass

from annasetu.domain.roles import ActiveRole


@dataclass(frozen=True)
class ShareRef:
    share_id: str
    site_id: str
    org_id: str | None


@dataclass(frozen=True)
class JobRef:
    job_id: str
    site_id: str
    org_id: str
    volunteer_id: str | None


@dataclass(frozen=True)
class ListingView:
    listing_id: str
    donor_id: str
    shares: tuple[ShareRef, ...] = ()
    jobs: tuple[JobRef, ...] = ()


def can_watch_listing(viewer: ActiveRole, listing: ListingView) -> bool:
    scope = viewer.scope_id
    match viewer.role:
        case "PLATFORM_ADMIN":
            return True
        case "DONOR":
            return listing.donor_id == scope
        case "SITE_INCHARGE":
            return any(s.site_id == scope for s in listing.shares)
        case "ORG_ADMIN":
            return any(s.org_id == scope for s in listing.shares) or any(
                j.org_id == scope for j in listing.jobs
            )
        case "VOLUNTEER":
            return any(_is_volunteer_on(viewer, j) for j in listing.jobs)
    return False


def can_watch_job(viewer: ActiveRole, job: JobRef, listing: ListingView) -> bool:
    scope = viewer.scope_id
    match viewer.role:
        case "PLATFORM_ADMIN":
            return True
        case "DONOR":
            return listing.donor_id == scope
        case "SITE_INCHARGE":
            return job.site_id == scope
        case "ORG_ADMIN":
            return job.org_id == scope
        case "VOLUNTEER":
            return _is_volunteer_on(viewer, job)
    return False


def _is_volunteer_on(viewer: ActiveRole, job: JobRef) -> bool:
    return job.volunteer_id == viewer.user_id and job.org_id == viewer.scope_id
