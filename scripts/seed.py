"""Load the demo world (accounts-roles 07).

    cd backend
    uv run python ../scripts/seed.py --dry-run
    uv run python ../scripts/seed.py --user-pool-id <AuthStack UserPoolId> --core-table <table>

Needs the deployed stack and AWS credentials (ap-south-1) unless --dry-run.
Emails come from data/seed/emails.local.json (git-ignored; see emails.example.json).
"""

import argparse
from datetime import date, datetime
from pathlib import Path

from annasetu import seed
from annasetu.domain.meal_service import IST

SEED_DIR = Path(__file__).resolve().parent.parent / "data" / "seed"


def main() -> int:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--dry-run", action="store_true", help="print the plan; touch nothing")
    args.add_argument("--user-pool-id")
    args.add_argument("--core-table")
    args.add_argument("--region", default="ap-south-1")
    args.add_argument(
        "--demo-date",
        type=date.fromisoformat,
        default=datetime.now(IST).date(),
        help="IST date of the demo evening for seeded Headcounts (default: today)",
    )
    opts = args.parse_args()

    world, emails = seed.load_world(SEED_DIR)
    plan = seed.plan(world, opts.demo_date)
    if opts.dry_run:
        print("\n".join(seed.describe(plan)))
        missing = seed.missing_emails(plan, emails)
        if missing:
            print(f"\nMissing emails ({len(missing)}): {', '.join(missing)}")
        return 0
    if not (opts.user_pool_id and opts.core_table):
        args.error("--user-pool-id and --core-table are required unless --dry-run")

    import boto3

    seed.apply(
        plan,
        emails,
        cognito=boto3.client("cognito-idp", region_name=opts.region),
        pool_id=opts.user_pool_id,
        dynamodb=boto3.client("dynamodb", region_name=opts.region),
        core_table=opts.core_table,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
