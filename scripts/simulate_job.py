"""Move a seeded Volunteer along real roads for one Job (demo only, D39).

    cd backend
    # deployed API, as the Job's Volunteer (ID token from a demo sign-in):
    uv run python ../scripts/simulate_job.py --job <jobId> --org <orgId> \
        --base-url <RestUrl> --token <idToken> [--routes]
    # in-process against the tables in CORE_TABLE / AUDIT_TABLE / EVENT_BUS_NAME:
    uv run python ../scripts/simulate_job.py --job <jobId> --org <orgId> --user <userId>

Positions go to `POST /jobs/{id}/positions` with `simulated: true`; the app
shows "Simulated". Stops when tracking stops (Hand-over).
"""

import argparse

from annasetu.simulator import (
    HttpTransport,
    InProcessTransport,
    LocationRoute,
    Simulator,
    StraightRoute,
)


def main() -> int:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--job", required=True)
    args.add_argument("--org", required=True, help="the Volunteer's Organization id")
    args.add_argument("--base-url")
    args.add_argument("--token")
    args.add_argument("--user", help="in-process mode: the Volunteer's user id")
    args.add_argument("--routes", action="store_true", help="Amazon Location roads (costs)")
    args.add_argument("--speed-kmh", type=float, default=20.0)
    opts = args.parse_args()

    role = f"VOLUNTEER:{opts.org}"
    if opts.base_url and opts.token:
        transport = HttpTransport(opts.base_url, opts.token, role)
    elif opts.user:
        transport = InProcessTransport(opts.user, role)
    else:
        args.error("give --base-url and --token, or --user")
    routes = StraightRoute()
    if opts.routes:
        import boto3

        routes = LocationRoute(boto3.client("geo-routes", region_name="ap-south-1"))
    state = Simulator(transport, routes, speed_kmh=opts.speed_kmh).run(opts.job)
    print(f"Tracking stopped; Job is {state}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
