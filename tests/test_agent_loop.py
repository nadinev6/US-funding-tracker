"""End-to-end tests for the OpenClaw Funding Researcher tools, security guards, and agent loop."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.config import assert_allowed_url, resolve_data_path
from agent.openclaw_agent import FundingResearcherAgent
from agent.tools import (
    export_tracker_csv,
    generate_brief,
    load_business_profile,
    load_pending_queue,
    load_tracker,
    load_verified_catalog,
    manage_tracker,
    remove_submission,
    run_verification_pass,
    save_business_profile,
    save_pending_queue,
    save_tracker,
    save_verified_catalog,
    score_eligibility,
    search_us_grants,
    submit_opportunity,
    verify_submission,
)


@pytest.fixture(autouse=True)
def preserve_data_files():
    """Restore starter data/ JSON files after each test so tests never leave debris."""
    profile_before = load_business_profile()
    tracker_before = load_tracker()
    queue_before = load_pending_queue()
    verified_before = load_verified_catalog()
    yield
    save_business_profile(profile_before)
    save_tracker(tracker_before)
    save_pending_queue(queue_before)
    save_verified_catalog(verified_before)


def test_openshell_security_guards():
    assert assert_allowed_url("https://api.grants.gov/v1/api/search2")
    assert assert_allowed_url("https://esd.ny.gov/programs")
    with pytest.raises(PermissionError):
        assert_allowed_url("https://evil.example.com/exfiltrate")
    with pytest.raises(PermissionError):
        resolve_data_path("../app.py")


def test_search_score_save_brief_loop():
    # 1. Search (offline deterministic mode for test speed & reproducibility)
    search_res = search_us_grants(
        query="NY tech grants closing soon",
        state="NY",
        scope="all",
        limit=5,
        allow_network=False,
    )
    assert search_res["total_returned"] >= 3
    first = search_res["opportunities"][0]
    assert first["rank"] == 1

    # 2. Score eligibility against NY LLC Early profile
    profile = load_business_profile()
    scored = score_eligibility("#1", profile)
    assert 0 <= scored["fit_score"] <= 100
    assert scored["matched_criteria"]

    # Check hard disqualifier (Nonprofit-only grant for LLC profile)
    nonprofit_score = score_eligibility("EDA-BUILD-TO-SCALE-2027", profile)
    assert nonprofit_score["fit_score"] <= 40
    assert any("Entity type" in d for d in nonprofit_score["potential_disqualifiers"])

    # 3. Save to tracker -> Update -> Remove
    add_res = manage_tracker("add", {"target": "#1", "status": "Drafting"})
    assert "error" not in add_res
    assert add_res["item"]["status"] == "Drafting"
    saved_id = add_res["item"]["id"]

    upd_res = manage_tracker("update_status", {"target": saved_id, "status": "Submitted"})
    assert upd_res["item"]["status"] == "Submitted"

    # 4. Generate brief
    brief = generate_brief(saved_id, allow_network=False)
    assert "### Funding Brief:" in brief["brief_markdown"]
    assert len(brief["required_documents"]) >= 2

    # 5. Export CSV strictly inside ./data/
    csv_path = Path(export_tracker_csv())
    assert csv_path.exists()
    assert csv_path.parent.name == "data"

    # 6. Remove from tracker
    rem_res = manage_tracker("remove", {"target": saved_id})
    assert rem_res["removed"]["id"] == saved_id


def test_agent_natural_language_workflow():
    agent = FundingResearcherAgent(mode="local_tools")

    r1 = agent.run_turn("Find federal or NY tech grants closing soon", allow_network=False)
    assert "#1." in r1["reply"]

    r2 = agent.run_turn("Score the top 3 against my profile", allow_network=False)
    assert "Eligibility Fit Evaluation" in r2["reply"]

    r3 = agent.run_turn("Add #1 to my tracker as Drafting", allow_network=False)
    assert "Tracker Updated" in r3["reply"]
    tracker_items = load_tracker()
    assert any(it["status"] == "Drafting" for it in tracker_items)

    r4 = agent.run_turn("Generate a brief for #1", allow_network=False)
    assert "Funding Brief:" in r4["reply"]


def test_community_submission_queue_and_verification_pass():
    # Confirm seeded queue has 3 pending demo entries covering verified, rejected, and flagged
    initial_queue = load_pending_queue()
    assert len(initial_queue) == 3
    assert all(item["status"] == "pending" for item in initial_queue)

    # Also test submitting a duplicate of an existing verified_catalog.json URL
    dup_res = submit_opportunity(
        url="https://esd.ny.gov/ny-ventures",
        scope="State",
        state="NY",
        note="Duplicate of NY Ventures already in verified catalog.",
    )
    assert "error" not in dup_res
    assert dup_res["submitted"]["status"] == "pending"

    # Also test SSRF private IP safety block
    ssrf_outcome = verify_submission(
        {"id": "SUB-SSRF", "url": "http://127.0.0.1:18789/admin", "scope": "Federal", "state": "ALL", "note": ""},
        allow_network=False,
    )
    assert ssrf_outcome["entry"]["status"] == "flagged"
    assert "SSRF" in ssrf_outcome["entry"]["verification_reason"]

    # Run full verification pass over all 4 pending items (offline mode)
    summary = run_verification_pass(allow_network=False)
    assert summary["processed"] == 4
    assert summary["verified"] == 1
    assert summary["flagged"] == 1
    assert summary["rejected"] == 2  # 1 expired SVOG + 1 duplicate NY Ventures

    # Verify newly promoted MBDA grant now appears in Tab 1 researcher searches
    search_res = search_us_grants(
        query="MBDA capital readiness grant",
        state="NY",
        scope="all",
        limit=6,
        allow_network=False,
    )
    ids = [o["id"] for o in search_res["opportunities"]]
    assert any("MBDA" in oid for oid in ids), f"Promoted MBDA grant missing from search: {ids}"
    assert search_res["verified_count"] >= 1

    # Confirm personal funding_tracker.json was NOT mutated by the community queue
    assert all("MBDA" not in it.get("id", "") for it in load_tracker())


def test_remove_community_submission_by_id_or_exact_url():
    first = submit_opportunity("https://example.gov/first")["submitted"]
    second = submit_opportunity("https://example.gov/second")["submitted"]

    removed_by_id = remove_submission(first["id"])
    assert removed_by_id["removed"]["id"] == first["id"]

    removed_by_url = remove_submission(second["url"])
    assert removed_by_url["removed"]["id"] == second["id"]
    assert remove_submission("https://example.gov/missing")["error"]


def test_agent_removes_community_submission_by_url():
    entry = submit_opportunity("https://example.gov/to-remove")["submitted"]
    agent = FundingResearcherAgent(mode="local_tools")

    result = agent.run_turn(f"Remove this submission from the queue: {entry['url']}", allow_network=False)

    assert "Submission Removed" in result["reply"]
    assert all(item["id"] != entry["id"] for item in load_pending_queue())

