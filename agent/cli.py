"""Scoped CLI entrypoint for OpenClaw skill tool invocations (JSON output)."""

from __future__ import annotations

import argparse
import json
import sys

from .tools import (
    generate_brief,
    load_business_profile,
    load_last_search_results,
    load_pending_queue,
    load_verified_catalog,
    manage_tracker,
    remove_submission,
    run_verification_pass,
    score_eligibility,
    search_us_grants,
    submit_opportunity,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m agent.cli",
        description="OpenClaw-scoped tools for US Small Business Funding Researcher & Tracker.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("profile", help="Print the saved business profile JSON.")

    p_search = sub.add_parser("search", help="Search US federal and state funding opportunities.")
    p_search.add_argument("--query", default="", help="Search query keywords.")
    p_search.add_argument("--state", default="", help="Two-letter US state code (defaults to profile state).")
    p_search.add_argument("--scope", default="all", choices=["all", "federal", "state"])
    p_search.add_argument("--limit", type=int, default=8)
    p_search.add_argument("--offline", action="store_true", help="Skip live Grants.gov network request.")

    p_score = sub.add_parser("score", help="Score eligibility of an opportunity or top N search results.")
    p_score.add_argument("--target", default="top3", help="Opportunity ID, #rank, or 'top3' / 'top5'.")

    p_tracker = sub.add_parser("tracker", help="List, add, update_status, or remove tracker items.")
    p_tracker.add_argument("--action", required=True, choices=["list", "add", "update_status", "remove"])
    p_tracker.add_argument("--target", default="", help="Opportunity ID, #rank, or name substring.")
    p_tracker.add_argument("--status", default="", help="Researching | Shortlisted | Drafting | Submitted")
    p_tracker.add_argument("--notes", default="", help="Optional notes.")

    p_brief = sub.add_parser("brief", help="Generate an actionable brief for an opportunity.")
    p_brief.add_argument("--target", required=True, help="Opportunity ID, #rank, or name substring.")
    p_brief.add_argument("--offline", action="store_true", help="Skip live Grants.gov detail fetch.")

    p_submit = sub.add_parser("submit", help="Submit a community funding URL to data/pending_queue.json.")
    p_submit.add_argument("--url", required=True, help="Funding opportunity URL.")
    p_submit.add_argument("--scope", default="Federal", choices=["Federal", "State"])
    p_submit.add_argument("--state", default="", help="Two-letter US state code (if State scope).")
    p_submit.add_argument("--note", default="", help="Optional submission note.")

    p_verify = sub.add_parser("verify-queue", help="Run OpenClaw verification over all pending queue items.")
    p_verify.add_argument("--offline", action="store_true", help="Use offline fallback extractor only.")

    p_queue = sub.add_parser("queue", help="List or remove entries in data/pending_queue.json.")
    p_queue.add_argument("--action", default="list", choices=["list", "remove"])
    p_queue.add_argument("--target", default="", help="Exact submission ID or exact URL (required for remove).")
    sub.add_parser("verified", help="List all entries in data/verified_catalog.json.")

    args = parser.parse_args(argv)
    profile = load_business_profile()

    if args.command == "profile":
        result = profile
    elif args.command == "search":
        state = args.state or profile.get("state", "NY")
        result = search_us_grants(
            query=args.query,
            state=state,
            scope=args.scope,
            limit=args.limit,
            allow_network=not args.offline,
        )
    elif args.command == "score":
        target = args.target.strip().lower()
        if target.startswith("top"):
            n = int(target.replace("top", "") or "3")
            last = load_last_search_results()
            if not last:
                last = search_us_grants(
                    query=profile.get("industry_keywords", ""),
                    state=profile.get("state", "NY"),
                    scope="all",
                    limit=max(n, 5),
                ).get("opportunities", [])
            scored = [score_eligibility(opp, profile) for opp in last[:n]]
            scored.sort(key=lambda x: x.get("fit_score", 0), reverse=True)
            result = {"profile": profile, "scores": scored}
        else:
            result = score_eligibility(args.target, profile)
    elif args.command == "tracker":
        item = {}
        if args.target:
            item["target"] = args.target
        if args.status:
            item["status"] = args.status
        if args.notes:
            item["notes"] = args.notes
        result = manage_tracker(args.action, item)
    elif args.command == "brief":
        result = generate_brief(args.target, allow_network=not args.offline)
    elif args.command == "submit":
        result = submit_opportunity(url=args.url, scope=args.scope, state=args.state, note=args.note)
    elif args.command == "verify-queue":
        result = run_verification_pass(allow_network=not args.offline)
    elif args.command == "queue":
        result = remove_submission(args.target) if args.action == "remove" else {"items": load_pending_queue()}
    elif args.command == "verified":
        result = {"items": load_verified_catalog()}
    else:
        parser.error(f"Unknown command: {args.command}")
        return 2

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
