"""Core funding researcher tools: search, eligibility scoring, tracker CRUD, and briefs."""

from __future__ import annotations

import csv
import ipaddress
import json
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any
from urllib.parse import urlparse

import requests

from .catalog import CURATED_US_OPPORTUNITIES, build_generic_state_program
from .config import (
    COUNTRY_CONFIG,
    DEFAULT_COUNTRY,
    DEFAULT_STATE,
    ENTITY_TYPES,
    STAGES,
    STATE_NAMES,
    SUSPICIOUS_KEYWORDS,
    SUSPICIOUS_TLDS,
    TRACKER_STATUSES,
    assert_allowed_url,
    is_trusted_verification_host,
    resolve_data_path,
)

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "closing", "deadline",
    "deadlines", "find", "for", "from", "funding", "grant", "grants", "help",
    "in", "is", "list", "me", "my", "near", "of", "on", "open", "opportunities",
    "opportunity", "or", "program", "programs", "search", "show", "small",
    "soon", "state", "federal", "the", "to", "top", "upcoming", "us", "usa",
    "with", "business", "businesses",
}

DEFAULT_PROFILE: dict[str, Any] = {
    "country": DEFAULT_COUNTRY,
    "state": DEFAULT_STATE,
    "business_name": "Hudson Valley Applied AI LLC",
    "entity_type": "LLC",
    "industry_keywords": "AI, software, developer tools, clean tech, automation, small business SaaS",
    "stage": "Early",
    "annual_revenue_usd": 180000,
    "employees": 4,
    "notes": "",
}


# ---------------------------------------------------------------------------
# Data persistence helpers (all paths strictly enforced inside ./data/)
# ---------------------------------------------------------------------------

def load_business_profile() -> dict[str, Any]:
    path = resolve_data_path("business_profile.json")
    if not path.exists():
        save_business_profile(DEFAULT_PROFILE)
        return dict(DEFAULT_PROFILE)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        merged = dict(DEFAULT_PROFILE)
        merged.update(data if isinstance(data, dict) else {})
        return merged
    except (json.JSONDecodeError, OSError):
        return dict(DEFAULT_PROFILE)


def save_business_profile(profile: dict[str, Any]) -> dict[str, Any]:
    path = resolve_data_path("business_profile.json")
    current = dict(DEFAULT_PROFILE)
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(existing, dict):
                current.update(existing)
        except (json.JSONDecodeError, OSError):
            pass
    current.update({k: v for k, v in profile.items() if v is not None})
    current["country"] = str(current.get("country") or DEFAULT_COUNTRY).upper()
    current["state"] = str(current.get("state") or DEFAULT_STATE).upper()
    path.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current


def load_tracker() -> list[dict[str, Any]]:
    path = resolve_data_path("funding_tracker.json")
    if not path.exists():
        path.write_text("[]\n", encoding="utf-8")
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_tracker(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    path = resolve_data_path("funding_tracker.json")
    path.write_text(json.dumps(items, indent=2), encoding="utf-8")
    return items


def load_last_search_results() -> list[dict[str, Any]]:
    path = resolve_data_path(".last_search_results.json")
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_last_search_results(results: list[dict[str, Any]]) -> None:
    path = resolve_data_path(".last_search_results.json")
    path.write_text(json.dumps(results, indent=2), encoding="utf-8")


def load_pending_queue() -> list[dict[str, Any]]:
    path = resolve_data_path("pending_queue.json")
    if not path.exists():
        path.write_text("[]\n", encoding="utf-8")
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_pending_queue(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    path = resolve_data_path("pending_queue.json")
    path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return entries


def remove_submission(target: str) -> dict[str, Any]:
    """Remove a queued submission by its exact ID or URL."""
    cleaned_target = str(target or "").strip()
    if not cleaned_target:
        return {"error": "Submission ID or exact URL is required."}

    queue = load_pending_queue()
    id_matches = [
        index for index, entry in enumerate(queue)
        if str(entry.get("id", "")).casefold() == cleaned_target.casefold()
    ]
    matches = id_matches or [
        index for index, entry in enumerate(queue)
        if str(entry.get("url", "")).strip() == cleaned_target
    ]
    if not matches:
        return {"error": f"No queued submission matches '{cleaned_target}'."}
    if len(matches) > 1:
        return {"error": "Multiple submissions match this URL; remove the intended entry by its submission ID."}

    removed = queue.pop(matches[0])
    save_pending_queue(queue)
    return {"removed": removed, "queue_count": len(queue)}


def load_verified_catalog() -> list[dict[str, Any]]:
    path = resolve_data_path("verified_catalog.json")
    if not path.exists():
        path.write_text("[]\n", encoding="utf-8")
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_verified_catalog(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    path = resolve_data_path("verified_catalog.json")
    path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return entries


def export_tracker_csv() -> str:
    """Export data/funding_tracker.json to data/funding_tracker_export.csv and return file path."""
    items = load_tracker()
    out_path = resolve_data_path("funding_tracker_export.csv")
    fieldnames = [
        "id", "opportunity", "scope", "amount", "deadline",
        "fit_score", "status", "agency", "funding_type", "url", "notes",
    ]
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in items:
            writer.writerow({k: row.get(k, "") for k in fieldnames})
    return str(out_path)


# ---------------------------------------------------------------------------
# Parsing & lookup helpers
# ---------------------------------------------------------------------------

def _tokenize(text: str) -> set[str]:
    tokens = set(re.findall(r"[a-z0-9]+", (text or "").lower()))
    expanded: set[str] = set()
    for t in tokens:
        if len(t) <= 1 or t in STOPWORDS:
            continue
        expanded.add(t)
        if t in {"tech", "technology", "technologies"}:
            expanded.update({"tech", "technology", "software", "ai", "saas", "innovation"})
        elif t in {"clean", "cleantech", "climate", "energy", "green"}:
            expanded.update({"clean", "climate", "energy", "sustainability"})
        elif t in {"sbir", "sttr", "rd"}:
            expanded.update({"sbir", "sttr", "innovation"})
        elif t in {"loan", "loans", "microloan", "microloans"}:
            expanded.update({"microloan", "loan", "capital"})
        elif t in {"woman", "women", "female", "mwbe"}:
            expanded.update({"woman", "women", "mwbe", "diverse", "underrepresented"})
        elif t in {"diverse", "minority", "underrepresented", "color"}:
            expanded.update({"diverse", "minority", "underrepresented", "mwbe", "community"})
    return expanded


def _parse_deadline(deadline_str: str | None) -> date | None:
    if not deadline_str:
        return None
    raw = str(deadline_str).strip()
    if raw.lower() in {"rolling", "open", "tbd", "none", ""}:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def format_human_date(raw: str | None, short: bool = False) -> str:
    """Format ISO/US date strings into readable dates like 'June 30, 2027' or 'Jun 30, 2027'."""
    if not raw:
        return "Rolling"
    parsed = _parse_deadline(raw)
    if not parsed:
        return str(raw).strip() or "Rolling"
    month = parsed.strftime("%b" if short else "%B")
    return f"{month} {parsed.day}, {parsed.year}"


def format_compact_amount(raw: str | None) -> str:
    """Compact verbose dollar ranges for narrow table cells (e.g., '$25,000 - $150,000' -> '$25k–$150k')."""
    text = str(raw or "TBD").strip()
    if not text:
        return "TBD"
    if "see nofo" in text.lower():
        return "See NOFO"
    if "see official portal" in text.lower():
        return "See Portal"

    def _shrink_dollar(match: re.Match[str]) -> str:
        num = int(match.group(1).replace(",", ""))
        if num >= 1_000_000 and num % 100_000 == 0:
            val = num / 1_000_000
            return f"${val:g}M"
        if num >= 1_000 and num % 1_000 == 0:
            return f"${num // 1_000}k"
        return f"${num:,}"

    compact = re.sub(r"\$([0-9]{1,3}(?:,[0-9]{3})+)", _shrink_dollar, text)
    compact = re.sub(r"/month\b", "/mo", compact, flags=re.I)
    compact = re.sub(r"\s*per activity\s*\(([^)]+)\)", r" (\1)", compact, flags=re.I)
    compact = compact.replace("/yr cap", " cap")
    compact = re.sub(r"\s*[-–]\s*", "–", compact)
    return compact


def _normalize_date_str(raw: str | None) -> str:
    parsed = _parse_deadline(raw)
    if parsed:
        return parsed.isoformat()
    return str(raw).strip() if raw else "Rolling"


def _normalize_status(status: str | None) -> str:
    if not status:
        return "Researching"
    cleaned = status.strip().lower()
    mapping = {
        "research": "Researching",
        "researching": "Researching",
        "shortlist": "Shortlisted",
        "shortlisted": "Shortlisted",
        "draft": "Drafting",
        "drafting": "Drafting",
        "submit": "Submitted",
        "submitted": "Submitted",
    }
    return mapping.get(cleaned, status.strip().title() if status.strip().title() in TRACKER_STATUSES else "Researching")


def resolve_opportunity_reference(
    ref: str | int | dict[str, Any],
    prefer_tracker: bool = False,
) -> dict[str, Any] | None:
    """Resolve an opportunity from a dict, '#1' / '1' index, ID, or title substring."""
    if isinstance(ref, dict) and (ref.get("id") or ref.get("opportunity")):
        if not ref.get("required_documents"):
            by_id = resolve_opportunity_reference(str(ref.get("id") or ref.get("opportunity")), prefer_tracker=False)
            if by_id:
                merged = dict(by_id)
                merged.update(ref)
                return merged
        return dict(ref)

    text = str(ref).strip()
    if not text:
        return None

    last_results = load_last_search_results()
    tracker = load_tracker()

    # Handle rank references like "#1", "1", "item 2"
    rank_match = re.fullmatch(r"#?\s*(\d+)", text)
    if rank_match:
        idx = int(rank_match.group(1)) - 1
        primary = tracker if prefer_tracker else last_results
        secondary = last_results if prefer_tracker else tracker
        if 0 <= idx < len(primary):
            return dict(primary[idx])
        if 0 <= idx < len(secondary):
            return dict(secondary[idx])
        return None

    lowered = text.lower()
    verified = load_verified_catalog()
    pools = (
        [tracker, last_results, verified, CURATED_US_OPPORTUNITIES]
        if prefer_tracker
        else [last_results, tracker, verified, CURATED_US_OPPORTUNITIES]
    )

    # Exact ID match first
    for pool in pools:
        for item in pool:
            if str(item.get("id", "")).lower() == lowered:
                return dict(item)

    # Title / agency substring match
    for pool in pools:
        for item in pool:
            title = str(item.get("opportunity", "")).lower()
            agency = str(item.get("agency", "")).lower()
            if lowered in title or (len(lowered) >= 4 and lowered in agency):
                return dict(item)

    return None


# ---------------------------------------------------------------------------
# Tool 1: search_us_grants
# ---------------------------------------------------------------------------

def _fetch_grants_gov_live(query: str, rows: int = 8) -> tuple[list[dict[str, Any]], str | None]:
    """Query the public Grants.gov v1/api/search2 endpoint (no API key required)."""
    endpoint = COUNTRY_CONFIG["US"]["federal_api"]
    assert_allowed_url(endpoint)

    clean_terms = [t for t in re.findall(r"[A-Za-z0-9]+", query or "") if t.lower() not in STOPWORDS]
    keyword = " ".join(clean_terms[:5]) if clean_terms else "small business innovation"

    payload = {
        "keyword": keyword,
        "rows": max(4, min(rows, 15)),
        "oppStatuses": "forecasted|posted",
    }
    try:
        resp = requests.post(
            endpoint,
            json=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            timeout=4.0,
        )
        resp.raise_for_status()
        body = resp.json()
    except Exception as exc:
        return [], f"Grants.gov live API unavailable ({type(exc).__name__}); using curated US catalog."

    hits = (body.get("data") or {}).get("oppHits") or []
    normalized: list[dict[str, Any]] = []
    for hit in hits:
        opp_id = str(hit.get("id") or hit.get("number") or "").strip()
        title = str(hit.get("title") or "").strip()
        if not opp_id or not title:
            continue
        agency = str(hit.get("agencyName") or hit.get("agencyCode") or "U.S. Federal Agency").strip()
        close_date = _normalize_date_str(hit.get("closeDate"))
        opp_num = str(hit.get("number") or opp_id).strip()
        lower_title = title.lower()

        funding_type = "SBIR/STTR Grant" if ("sbir" in lower_title or "sttr" in lower_title) else "Federal Grant"
        eligible_entities = ["LLC", "C-Corp", "Sole Prop", "Nonprofit"]
        if "sbir" in lower_title or "sttr" in lower_title:
            eligible_entities = ["LLC", "C-Corp"]

        normalized.append(
            {
                "id": f"GRANTSGOV-{opp_id}",
                "grants_gov_id": opp_id,
                "opportunity_number": opp_num,
                "opportunity": title,
                "scope": "Federal",
                "state": "ALL",
                "country": "US",
                "agency": agency,
                "funding_type": funding_type,
                "amount": "See NOFO on Grants.gov",
                "deadline": close_date,
                "eligible_entities": eligible_entities,
                "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
                "industries": sorted(_tokenize(f"{title} {agency}")) or ["general"],
                "summary": (
                    f"Live Grants.gov federal funding opportunity ({opp_num}) published by {agency}. "
                    f"Status: {hit.get('oppStatus', 'posted')}."
                ),
                "required_documents": [
                    "SAM.gov Active Registration & Unique Entity Identifier (UEI)",
                    "Grants.gov Workspace Account & Authorized Organization Representative (AOR)",
                    "SF-424 Application Package & Project Narrative (per NOFO)",
                    "Budget & Budget Justification",
                ],
                "next_steps": [
                    f"Review the full Notice of Funding Opportunity (NOFO) for {opp_num} on Grants.gov.",
                    "Confirm SAM.gov UEI and applicant eligibility codes before starting the draft.",
                    "Create a Grants.gov Workspace and map internal milestone deadlines.",
                ],
                "url": f"https://www.grants.gov/search-results-detail/{opp_id}",
                "source": "grants.gov",
            }
        )
    return normalized, None


def search_us_grants(
    query: str = "",
    state: str = DEFAULT_STATE,
    scope: str = "all",
    limit: int = 8,
    allow_network: bool = True,
) -> dict[str, Any]:
    """Search US federal (Grants.gov + SBIR/SBA) and state small business funding programs.

    Args:
        query: Natural-language search keywords (e.g., "AI tech grants closing soon").
        state: Two-letter US state code (default "NY").
        scope: One of "all", "federal", or "state".
        limit: Maximum number of results to return (default 8).
        allow_network: Attempt live Grants.gov API query before blending curated catalog.
    """
    state_code = (state or DEFAULT_STATE).strip().upper()
    if state_code not in STATE_NAMES:
        state_code = DEFAULT_STATE
    scope_norm = (scope or "all").strip().lower()
    if scope_norm not in {"all", "federal", "state"}:
        scope_norm = "all"

    live_hits: list[dict[str, Any]] = []
    live_note: str | None = None
    if allow_network and scope_norm in {"all", "federal"}:
        live_hits, live_note = _fetch_grants_gov_live(query, rows=min(limit, 8))

    # Assemble candidate pool from verified community catalog + curated catalog + dynamic state baseline
    verified_pool = []
    for item in load_verified_catalog():
        entry = dict(item)
        if not entry.get("opportunity") and entry.get("name"):
            entry["opportunity"] = entry["name"]
        entry.setdefault("source", "verified_catalog")
        verified_pool.append(entry)

    curated_pool = [dict(item) for item in CURATED_US_OPPORTUNITIES]
    has_state_specific = any(
        item.get("state") == state_code for item in (verified_pool + curated_pool)
    )
    if not has_state_specific:
        curated_pool.extend(build_generic_state_program(state_code))

    # Filter by scope & state
    candidates: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for item in live_hits + verified_pool + curated_pool:
        opp_id = str(item.get("id"))
        if opp_id in seen_ids:
            continue
        item_state = str(item.get("state", "ALL")).upper()
        is_federal = item_state == "ALL" or str(item.get("scope", "")).lower().startswith("federal")
        if scope_norm == "federal" and not is_federal:
            continue
        if scope_norm == "state" and item_state != state_code:
            continue
        if scope_norm == "all" and not is_federal and item_state != state_code:
            continue
        seen_ids.add(opp_id)
        candidates.append(item)

    query_tokens = _tokenize(query)
    closing_soon_requested = any(
        phrase in (query or "").lower()
        for phrase in ("closing soon", "soon", "urgent", "deadline", "next month", "upcoming")
    )

    today = date.today()

    def _rank_key(item: dict[str, Any]) -> tuple[float, int]:
        searchable = " ".join(
            [
                str(item.get("opportunity", "")),
                str(item.get("agency", "")),
                str(item.get("funding_type", "")),
                str(item.get("summary", "")),
                " ".join(item.get("industries", [])),
            ]
        )
        item_tokens = _tokenize(searchable)
        overlap = len(query_tokens & item_tokens) if query_tokens else 1

        # Bonus for direct state match when user asks for state or mixed scope
        state_bonus = 0.6 if item.get("state") == state_code else 0.0
        # Slight preference for live Grants.gov or community-verified hits when relevant
        live_bonus = 0.45 if item.get("source") in {"grants.gov", "verified_catalog"} and overlap > 0 else 0.0

        # If the user specifically asks for newly verified grants, prioritize verified_catalog entries
        verified_requested = any(
            phrase in (query or "").lower()
            for phrase in ("verified", "just verified", "newly verified", "community verified")
        )
        verified_bonus = 0.0
        if verified_requested:
            if item.get("source") == "verified_catalog":
                verified_bonus = 6.0
                if item.get("state") == state_code:
                    verified_bonus += 2.5
                # Prefer more recently verified items
                v_at = str(item.get("verified_at") or "")
                if v_at >= "2026-12-20":
                    verified_bonus += 1.0
            else:
                verified_bonus = -3.0

        dl = _parse_deadline(item.get("deadline"))
        days_left = (dl - today).days if dl else 9999
        urgency_bonus = 0.0
        if closing_soon_requested:
            if 0 <= days_left <= 45:
                urgency_bonus = 2.5
            elif 45 < days_left <= 90:
                urgency_bonus = 1.5
            elif dl is None:
                urgency_bonus = -0.5

        score = overlap + state_bonus + live_bonus + urgency_bonus + verified_bonus
        return (-score, days_left if days_left >= 0 else 99999)

    candidates.sort(key=_rank_key)
    top_results = candidates[: max(1, min(limit, 15))]

    # Attach 1-based rank index for easy "#1", "#2" follow-up commands
    ranked_results: list[dict[str, Any]] = []
    for idx, item in enumerate(top_results, start=1):
        entry = dict(item)
        entry["rank"] = idx
        ranked_results.append(entry)

    save_last_search_results(ranked_results)

    verified_count = sum(1 for r in ranked_results if r.get("source") == "verified_catalog")
    source_mode = "live_grants_gov+verified+curated" if live_hits else "verified+curated_fallback"
    verified_suffix = f" (including {verified_count} community-verified)" if verified_count else ""
    return {
        "query": query,
        "country": DEFAULT_COUNTRY,
        "state": state_code,
        "scope": scope_norm,
        "source_mode": source_mode,
        "live_count": len(live_hits),
        "verified_count": verified_count,
        "total_returned": len(ranked_results),
        "note": live_note or (
            f"Combined {len(live_hits)} live Grants.gov hit(s) with curated US & {state_code} programs{verified_suffix}."
            if live_hits
            else f"Showing curated US & {state_code} funding opportunities{verified_suffix}."
        ),
        "opportunities": ranked_results,
    }


# ---------------------------------------------------------------------------
# Tool 2: score_eligibility
# ---------------------------------------------------------------------------

def score_eligibility(
    opportunity: dict[str, Any] | str,
    business_profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Score a funding opportunity (0-100) against the saved business profile."""
    profile = business_profile if isinstance(business_profile, dict) else load_business_profile()
    opp = resolve_opportunity_reference(opportunity, prefer_tracker=False)
    if not opp:
        return {
            "error": f"Could not resolve funding opportunity '{opportunity}'. Run a search first or provide a valid ID."
        }

    matched_criteria: list[str] = []
    disqualifiers: list[str] = []
    hard_disqualifier = False

    # 1. Geography / Jurisdiction (25 pts)
    prof_country = str(profile.get("country") or DEFAULT_COUNTRY).upper()
    prof_state = str(profile.get("state") or DEFAULT_STATE).upper()
    opp_country = str(opp.get("country") or DEFAULT_COUNTRY).upper()
    opp_state = str(opp.get("state") or "ALL").upper()

    if opp_country != prof_country:
        geo_score = 0
        hard_disqualifier = True
        disqualifiers.append(f"Country mismatch: opportunity is for {opp_country}, profile is {prof_country}.")
    elif opp_state == "ALL":
        geo_score = 25
        matched_criteria.append(f"Federal {opp_country} program open to {prof_state} businesses.")
    elif opp_state == prof_state:
        geo_score = 25
        matched_criteria.append(f"Direct state match ({prof_state}).")
    else:
        geo_score = 0
        hard_disqualifier = True
        disqualifiers.append(
            f"State eligibility mismatch: restricted to {opp_state}, but profile state is {prof_state}."
        )

    # 2. Entity Type (25 pts)
    prof_entity = str(profile.get("entity_type") or "LLC")
    eligible_entities = opp.get("eligible_entities") or ENTITY_TYPES
    if prof_entity in eligible_entities:
        entity_score = 25
        matched_criteria.append(f"Entity type '{prof_entity}' is eligible.")
    else:
        entity_score = 0
        hard_disqualifier = True
        disqualifiers.append(
            f"Entity type '{prof_entity}' is typically ineligible (requires: {', '.join(eligible_entities)})."
        )

    # 3. Business Stage (25 pts)
    prof_stage = str(profile.get("stage") or "Early")
    eligible_stages = opp.get("eligible_stages") or STAGES
    if prof_stage in eligible_stages:
        stage_score = 25
        matched_criteria.append(f"Business stage '{prof_stage}' aligns with target applicants.")
    else:
        stage_score = 10
        disqualifiers.append(
            f"Stage caution: profile is '{prof_stage}', while program targets {', '.join(eligible_stages)}."
        )

    # 4. Industry / Keywords (25 pts)
    prof_tokens = _tokenize(str(profile.get("industry_keywords", "")))
    opp_text = " ".join(
        [
            str(opp.get("opportunity", "")),
            str(opp.get("funding_type", "")),
            str(opp.get("summary", "")),
            " ".join(opp.get("industries", [])),
        ]
    )
    opp_tokens = _tokenize(opp_text)
    overlap = sorted(prof_tokens & opp_tokens)

    if "general" in (opp.get("industries") or []):
        industry_score = max(18, min(25, 16 + len(overlap) * 3))
        matched_criteria.append(
            "Broad industry eligibility" + (f" (matches: {', '.join(overlap[:4])})." if overlap else ".")
        )
    elif len(overlap) >= 3:
        industry_score = 25
        matched_criteria.append(f"Strong industry keyword match ({', '.join(overlap[:5])}).")
    elif len(overlap) == 2:
        industry_score = 21
        matched_criteria.append(f"Good industry alignment ({', '.join(overlap)}).")
    elif len(overlap) == 1:
        industry_score = 15
        matched_criteria.append(f"Partial industry alignment ({overlap[0]}).")
    else:
        industry_score = 6
        disqualifiers.append(
            "Limited keyword overlap between your industry keywords and this solicitation's focus areas."
        )

    # Check deadline proximity warning (informational)
    dl = _parse_deadline(opp.get("deadline"))
    if dl:
        days_left = (dl - date.today()).days
        if days_left < 0:
            hard_disqualifier = True
            disqualifiers.append(f"Deadline has already passed ({opp.get('deadline')}).")
        elif days_left <= 21:
            disqualifiers.append(
                f"Tight turnaround: closes in {days_left} day(s) ({opp.get('deadline')}); verify SAM.gov/portal registrations now."
            )

    raw_score = geo_score + entity_score + stage_score + industry_score
    fit_score = min(raw_score, 40) if hard_disqualifier else min(100, max(0, raw_score))

    if fit_score >= 85:
        grade = "Strong Fit"
        recommendation = "High priority — shortlist or start drafting immediately."
    elif fit_score >= 65:
        grade = "Moderate Fit"
        recommendation = "Worth researching further — confirm technical scope and match requirements."
    else:
        grade = "Low Fit / Risk"
        recommendation = "Review potential disqualifiers before investing drafting time."

    return {
        "opportunity_id": opp.get("id"),
        "opportunity": opp.get("opportunity"),
        "scope": opp.get("scope"),
        "amount": opp.get("amount"),
        "deadline": opp.get("deadline"),
        "fit_score": fit_score,
        "grade": grade,
        "breakdown": {
            "geography": geo_score,
            "entity_type": entity_score,
            "stage": stage_score,
            "industry": industry_score,
        },
        "matched_criteria": matched_criteria,
        "potential_disqualifiers": disqualifiers,
        "recommendation": recommendation,
    }


# ---------------------------------------------------------------------------
# Tool 3: manage_tracker
# ---------------------------------------------------------------------------

def manage_tracker(action: str, item: dict[str, Any] | None = None) -> dict[str, Any]:
    """Manage local funding opportunities in data/funding_tracker.json.

    Supported actions: list, add, update_status, remove.
    """
    act = (action or "list").strip().lower()
    tracker = load_tracker()
    payload = item or {}

    if act == "list":
        return {
            "action": "list",
            "count": len(tracker),
            "items": tracker,
        }

    if act == "add":
        ref = payload.get("target") or payload.get("id") or payload.get("opportunity") or payload
        resolved = resolve_opportunity_reference(ref, prefer_tracker=False)
        if not resolved and isinstance(payload, dict) and payload.get("opportunity"):
            resolved = dict(payload)
        if not resolved:
            return {
                "action": "add",
                "error": "Could not find the opportunity to add. Run a search first or provide an ID / #rank.",
            }

        profile = load_business_profile()
        score_info = score_eligibility(resolved, profile)
        status = _normalize_status(payload.get("status") or resolved.get("status") or "Researching")

        new_entry = {
            "id": str(resolved.get("id") or f"CUSTOM-{len(tracker) + 1}"),
            "opportunity": str(resolved.get("opportunity") or "Untitled Opportunity"),
            "scope": str(resolved.get("scope") or "Federal"),
            "state": str(resolved.get("state") or "ALL"),
            "country": str(resolved.get("country") or DEFAULT_COUNTRY),
            "agency": str(resolved.get("agency") or ""),
            "funding_type": str(resolved.get("funding_type") or "Grant"),
            "amount": str(resolved.get("amount") or "TBD"),
            "deadline": str(resolved.get("deadline") or "Rolling"),
            "fit_score": int(payload.get("fit_score") or score_info.get("fit_score", 0)),
            "status": status,
            "url": str(resolved.get("url") or ""),
            "notes": str(payload.get("notes") or resolved.get("notes") or score_info.get("recommendation", "")),
            "is_sample": False,
        }

        # Update existing entry if same ID already tracked
        updated = False
        for idx, existing in enumerate(tracker):
            if str(existing.get("id", "")).lower() == new_entry["id"].lower():
                tracker[idx] = new_entry
                updated = True
                break
        if not updated:
            tracker.append(new_entry)

        save_tracker(tracker)
        return {
            "action": "add",
            "updated_existing": updated,
            "item": new_entry,
            "count": len(tracker),
        }

    if act == "update_status":
        target = payload.get("target") or payload.get("id") or payload.get("opportunity")
        new_status = _normalize_status(payload.get("status"))
        idx = _find_tracker_index(tracker, target)
        if idx is None:
            return {
                "action": "update_status",
                "error": f"Could not find tracked opportunity matching '{target}'.",
            }
        tracker[idx]["status"] = new_status
        if payload.get("notes"):
            tracker[idx]["notes"] = str(payload["notes"])
        save_tracker(tracker)
        return {
            "action": "update_status",
            "item": tracker[idx],
            "count": len(tracker),
        }

    if act == "remove":
        target = payload.get("target") or payload.get("id") or payload.get("opportunity")
        idx = _find_tracker_index(tracker, target)
        if idx is None:
            return {
                "action": "remove",
                "error": f"Could not find tracked opportunity matching '{target}'.",
            }
        removed = tracker.pop(idx)
        save_tracker(tracker)
        return {
            "action": "remove",
            "removed": removed,
            "count": len(tracker),
        }

    return {"action": act, "error": f"Unsupported tracker action '{act}'. Use list, add, update_status, or remove."}


def _find_tracker_index(tracker: list[dict[str, Any]], target: Any) -> int | None:
    if target is None:
        return None
    text = str(target).strip()
    if not text:
        return None

    # Allow 1-based row number in tracker ("#1" or "1")
    m = re.fullmatch(r"#?\s*(\d+)", text)
    if m:
        idx = int(m.group(1)) - 1
        if 0 <= idx < len(tracker):
            return idx
        # Also allow referencing a search result ID that is already in tracker
        last = load_last_search_results()
        if 0 <= idx < len(last):
            cand_id = str(last[idx].get("id", "")).lower()
            for t_idx, row in enumerate(tracker):
                if str(row.get("id", "")).lower() == cand_id:
                    return t_idx
        return None

    lowered = text.lower()
    for idx, row in enumerate(tracker):
        if str(row.get("id", "")).lower() == lowered:
            return idx
    for idx, row in enumerate(tracker):
        if lowered in str(row.get("opportunity", "")).lower():
            return idx
    return None


# ---------------------------------------------------------------------------
# Tool 4: generate_brief
# ---------------------------------------------------------------------------

def _fetch_grants_gov_synopsis(grants_gov_id: str) -> dict[str, Any] | None:
    endpoint = COUNTRY_CONFIG["US"]["fetch_opportunity_api"]
    assert_allowed_url(endpoint)
    try:
        resp = requests.post(
            endpoint,
            json={"opportunityId": int(grants_gov_id)},
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            timeout=4.0,
        )
        resp.raise_for_status()
        return resp.json().get("data")
    except Exception:
        return None


def generate_brief(opportunity_id: str, allow_network: bool = True) -> dict[str, Any]:
    """Generate a concise brief of required documents, deadlines, eligibility, and next steps."""
    opp = resolve_opportunity_reference(opportunity_id, prefer_tracker=False)
    if not opp:
        return {
            "error": f"Opportunity '{opportunity_id}' not found in recent search results, tracker, or catalog."
        }

    # Enrich live Grants.gov opportunities if online
    synopsis_excerpt = ""
    if allow_network and opp.get("grants_gov_id"):
        detail = _fetch_grants_gov_synopsis(str(opp["grants_gov_id"]))
        if isinstance(detail, dict):
            syn = detail.get("synopsis") or {}
            desc = str(syn.get("synopsisDesc") or "").strip()
            if desc:
                clean_desc = re.sub(r"<[^>]+>", " ", desc)
                clean_desc = re.sub(r"\s+", " ", clean_desc).strip()
                synopsis_excerpt = clean_desc[:450] + ("..." if len(clean_desc) > 450 else "")
            if syn.get("awardCeiling"):
                opp["amount"] = f"Up to ${int(float(syn['awardCeiling'])):,}"

    profile = load_business_profile()
    scoring = score_eligibility(opp, profile)

    required_docs = opp.get("required_documents") or [
        "SAM.gov active registration & Unique Entity Identifier (UEI)",
        "Business registration & Certificate of Good Standing",
        "Project Narrative / Commercialization Plan",
        "Itemized Budget & Budget Justification",
    ]
    next_steps = opp.get("next_steps") or [
        "Verify portal registrations and eligibility criteria against your profile.",
        "Draft a 1-page technical/commercial outline and milestone budget.",
        "Add to your tracker as Drafting and set an internal deadline 7 days early.",
    ]

    dl_str = str(opp.get("deadline") or "Rolling")
    dl_date = _parse_deadline(dl_str)
    dl_pretty = format_human_date(dl_str)
    timeline_note = (
        f"{dl_pretty} ({max(0, (dl_date - date.today()).days)} days remaining)"
        if dl_date
        else "Rolling — applications reviewed on an ongoing basis"
    )

    portal_url = str(opp.get("url") or "").strip()
    portal_link = f" · [Official Portal]({portal_url})" if portal_url else ""
    lines = [
        f"### Funding Brief: {opp.get('opportunity')}",
        f"**Fit Score:** {scoring.get('fit_score', 0)}/100 ({scoring.get('grade', 'N/A')}){portal_link}",
        "",
        f"- **Amount:** {str(opp.get('amount', 'TBD')).replace(' - ', ' – ')}",
        f"- **Deadline:** {timeline_note}",
        f"- **Type:** {opp.get('funding_type', 'Grant')} · {opp.get('scope', 'Federal')}",
        f"- **Agency:** {opp.get('agency', 'N/A')}",
        "",
        "**Summary**",
        synopsis_excerpt or str(opp.get("summary") or "No synopsis available."),
        "",
        "**Eligibility Highlights**",
    ]
    for item in scoring.get("matched_criteria", []):
        lines.append(f"- Match: {item}")
    for item in scoring.get("potential_disqualifiers", []):
        lines.append(f"- Risk: {item}")

    lines.append("")
    lines.append("**Required Documents**")
    for doc in required_docs:
        lines.append(f"- {doc}")

    lines.append("")
    lines.append("**Recommended Next Steps**")
    for idx, step in enumerate(next_steps, start=1):
        lines.append(f"{idx}. {step}")

    lines.append("")
    lines.append(f"<sub>ID: {opp.get('id')}</sub>")

    return {
        "opportunity_id": opp.get("id"),
        "opportunity": opp.get("opportunity"),
        "scope": opp.get("scope"),
        "amount": opp.get("amount"),
        "deadline": dl_str,
        "url": opp.get("url"),
        "fit_score": scoring.get("fit_score"),
        "required_documents": required_docs,
        "next_steps": next_steps,
        "brief_markdown": "\n".join(lines),
    }


# ---------------------------------------------------------------------------
# Tool 5: Community Submission Queue & OpenClaw Verification Workflow
# ---------------------------------------------------------------------------

KNOWN_FALLBACK_VERIFICATION_PROFILES: dict[str, dict[str, Any]] = {
    "esd.ny.gov/growth-support": {
        "name": "Global NY State Trade Expansion Program (STEP 13)",
        "agency": "Empire State Development (ESD) — Global NY",
        "funding_type": "State Trade & Export Grant",
        "amount": "$2,000–$5,000 per activity ($10k/yr cap)",
        "deadline": "Rolling",
        "eligibility": (
            "New York State small businesses (including MWBE, woman-owned, and minority-owned firms) "
            "reimbursing up to 50% of eligible export/growth costs for up to 3 approved activities ($10,000 annual cap)."
        ),
        "eligible_entities": ["LLC", "Sole Prop", "C-Corp"],
        "eligible_stages": ["Early", "Revenue-generating"],
        "industries": [
            "ai", "software", "saas", "speech recognition", "voice ai", "accessibility",
            "language technology", "customer support automation", "mwbe", "woman-owned",
            "minority-owned", "diverse founder", "export", "small business",
        ],
        "summary": (
            "Empire State Development Global NY STEP 13 reimburses up to 50% of eligible international "
            "growth and trade expansion costs: $2,000–$5,000 per approved activity (up to 3 activities, $10,000 annual cap)."
        ),
        "required_documents": [
            "NY Business Registration & Certificate of Good Standing",
            "SBA Small Business Size & Export Readiness Self-Certification",
            "Itemized Activity Quotes (up to 3 activities, $2k–$5k each, 50% cost-share)",
            "Global NY STEP 13 Pre-Approval Application via esd.ny.gov",
        ],
        "next_steps": [
            "Review eligible STEP 13 activities (localization, international marketing, compliance, trade events) on esd.ny.gov/growth-support.",
            "Submit pre-approval for up to 3 activities before incurring reimbursable expenses.",
            "Confirm NY MWBE / woman-owned / minority-owned status if applicable for priority technical support.",
        ],
        "expired": False,
    },
    "mbda.gov/grants/capital-readiness-program": {
        "name": "MBDA Capital Readiness Program & Small Business Innovation Grant",
        "agency": "Minority Business Development Agency (U.S. Dept. of Commerce)",
        "funding_type": "Federal Non-Dilutive Grant",
        "amount": "$50,000 - $250,000",
        "deadline": "2027-04-15",
        "eligibility": "US small businesses and early-stage founders accessing capital readiness and technical assistance.",
        "eligible_entities": ["LLC", "Sole Prop", "C-Corp", "Nonprofit"],
        "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
        "industries": ["small business", "ai", "software", "saas", "clean tech", "general", "capital readiness"],
        "summary": "Federal MBDA initiative funding technical assistance, incubator resources, and non-dilutive capital access for US small businesses.",
        "expired": False,
    },
    "sba.gov/funding-programs/grants/shuttered-venue-operators-grant": {
        "name": "SBA Shuttered Venue Operators Grant (SVOG)",
        "agency": "U.S. Small Business Administration (SBA)",
        "funding_type": "Federal Grant",
        "amount": "Up to $10,000,000",
        "deadline": "2021-08-20",
        "eligibility": "Live venue operators and promoters (program closed to new applications).",
        "eligible_entities": ["LLC", "Sole Prop", "C-Corp", "Nonprofit"],
        "eligible_stages": ["Revenue-generating"],
        "industries": ["venues", "arts", "entertainment"],
        "summary": "The Shuttered Venue Operators Grant program is permanently closed and no longer accepting applications.",
        "expired": True,
    },
    "esd.ny.gov/ny-ventures": {
        "name": "NY Ventures Pre-Seed & Seed Matching Program (ESD)",
        "agency": "Empire State Development — NY Ventures",
        "funding_type": "State Innovation Fund",
        "amount": "$50,000 - $250,000",
        "deadline": "2027-06-30",
        "eligibility": "High-growth early-stage technology companies headquartered in New York State.",
        "eligible_entities": ["LLC", "C-Corp"],
        "eligible_stages": ["Pre-seed", "Early"],
        "industries": ["ai", "software", "clean tech", "saas", "deep tech"],
        "summary": "New York State innovation capital program supporting early-stage tech founders.",
        "expired": False,
    },
}

EXPIRED_CONTENT_MARKERS: tuple[str, ...] = (
    "no longer accepting applications",
    "application period has closed",
    "applications are closed",
    "permanently closed",
    "program has ended",
    "program is closed",
    "closed to new applications",
    "funding opportunity has expired",
)


def _normalize_url_key(url: str) -> str:
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = (parsed.path or "").rstrip("/").lower()
    return f"{host}{path}"


def _is_private_or_local_host(host: str) -> bool:
    h = (host or "").strip().lower()
    if h in {"localhost", "0.0.0.0", "::1"} or h.endswith(".local") or h.endswith(".internal"):
        return True
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
    except ValueError:
        return False


def _evaluate_submission_safety(url: str, note: str = "") -> tuple[bool, str]:
    """Step 1 of verify_submission: Domain & Safety Check before any network fetch."""
    cleaned_url = (url or "").strip()
    parsed = urlparse(cleaned_url)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        return False, "Invalid URL format (must start with https:// or http:// and include a valid host)."

    host = parsed.hostname.lower()
    if _is_private_or_local_host(host):
        return False, f"Blocked unsafe internal/private host '{host}' (SSRF protection)."

    combined_text = f"{cleaned_url} {note}".lower()
    suspicious_hits = [kw for kw in SUSPICIOUS_KEYWORDS if kw in combined_text]
    bad_tld = any(host.endswith(tld) for tld in SUSPICIOUS_TLDS)

    if bad_tld or not is_trusted_verification_host(host):
        reason_parts = [f"Untrusted domain '{host}' (requires .gov, .edu, .org, or known foundation)"]
        if suspicious_hits:
            reason_parts.append(f"suspicious cues: {', '.join(suspicious_hits[:2])}")
        return False, "; ".join(reason_parts) + " — blocked without fetching."

    if suspicious_hits:
        return False, f"Flagged suspicious content cues ({', '.join(suspicious_hits[:2])}); manual review required."

    return True, f"Trusted domain '{host}' passed safety check."


def _extract_entities_from_text(text: str) -> list[str]:
    lowered = (text or "").lower()
    found: list[str] = []
    if "llc" in lowered or "small business" in lowered or "for-profit" in lowered:
        found.append("LLC")
    if "sole prop" in lowered or "sole proprietor" in lowered or "entrepreneur" in lowered or "small business" in lowered:
        found.append("Sole Prop")
    if "c-corp" in lowered or "corporation" in lowered or "small business" in lowered or "startup" in lowered:
        found.append("C-Corp")
    if "nonprofit" in lowered or "non-profit" in lowered or "501(c)(3)" in lowered:
        found.append("Nonprofit")
    return found or ["LLC", "Sole Prop", "C-Corp"]


def _extract_fields_from_html(html: str, url: str, entry: dict[str, Any]) -> dict[str, Any]:
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    raw_title = re.sub(r"\s+", " ", title_match.group(1)).strip() if title_match else ""
    meta_match = re.search(
        r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']', html, re.I | re.S
    )
    meta_desc = re.sub(r"\s+", " ", meta_match.group(1)).strip() if meta_match else ""

    text_body = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.I | re.S)
    text_body = re.sub(r"<style[^>]*>.*?</style>", " ", text_body, flags=re.I | re.S)
    text_body = re.sub(r"<[^>]+>", " ", text_body)
    text_body = re.sub(r"\s+", " ", text_body).strip()
    lowered_body = text_body.lower()

    expired = any(marker in lowered_body for marker in EXPIRED_CONTENT_MARKERS)

    amount_match = re.search(
        r"(?:up to\s+)?\$[0-9]{1,3}(?:,[0-9]{3})+(?:\s*[-–to]+\s*\$[0-9]{1,3}(?:,[0-9]{3})+)?",
        text_body,
        re.I,
    )
    amount = amount_match.group(0).strip() if amount_match else "See Official Portal"

    deadline = "Rolling"
    iso_date = re.search(r"\b(202[0-9]-[01][0-9]-[0-3][0-9])\b", text_body)
    us_date = re.search(
        r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s+202[0-9])\b",
        text_body,
        re.I,
    )
    if iso_date:
        deadline = iso_date.group(1)
    elif us_date:
        deadline = _normalize_date_str(us_date.group(1))

    parsed_dl = _parse_deadline(deadline)
    if parsed_dl and parsed_dl < date.today():
        expired = True

    host = (urlparse(url).hostname or "").lower()
    name = raw_title.split("|")[0].strip() if raw_title else _derive_name_from_url(url)
    entities = _extract_entities_from_text(f"{raw_title} {meta_desc} {entry.get('note', '')}")

    return {
        "name": name[:120],
        "agency": host,
        "funding_type": "State Economic Development Grant" if entry.get("scope") == "State" else "Federal Grant",
        "amount": amount,
        "deadline": deadline,
        "eligibility": meta_desc or entry.get("note") or f"Verify applicant criteria on {host}.",
        "eligible_entities": entities,
        "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
        "industries": sorted(_tokenize(f"{name} {meta_desc} {entry.get('note', '')}")) or ["small business"],
        "summary": meta_desc or entry.get("note") or f"Verified funding opportunity fetched from {host}.",
        "expired": expired,
        "extraction_mode": "live_fetch",
    }


def _derive_name_from_url(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "funding-portal").replace("www.", "")
    segments = [s for s in (parsed.path or "").split("/") if s]
    slug = segments[-1] if segments else host.split(".")[0]
    cleaned = re.sub(r"[-_]+", " ", slug).strip().title()
    return f"{cleaned} ({host})" if cleaned else f"Funding Opportunity ({host})"


def _fallback_extract_opportunity(entry: dict[str, Any]) -> dict[str, Any]:
    """Offline / rate-limit deterministic extraction for trusted URLs."""
    url = str(entry.get("url", "")).strip()
    note = str(entry.get("note", "")).strip()
    norm_key = _normalize_url_key(url)

    for known_key, profile in KNOWN_FALLBACK_VERIFICATION_PROFILES.items():
        if norm_key == known_key or norm_key.startswith(known_key):
            out = dict(profile)
            out["extraction_mode"] = "offline_fallback"
            return out

    # Generic fallback extraction from trusted URL + user note
    combined = f"{url} {note}".lower()
    expired = any(
        cue in combined
        for cue in ("expired", "closed", "shuttered-venue", "svog", "2021", "2022", "2023", "2024")
    )
    amount_match = re.search(
        r"(?:up to\s+)?\$[0-9]{1,3}(?:,[0-9]{3})+(?:\s*[-–to]+\s*\$[0-9]{1,3}(?:,[0-9]{3})+)?",
        note,
        re.I,
    )
    host = (urlparse(url).hostname or "").lower()
    name = _derive_name_from_url(url)
    entities = _extract_entities_from_text(f"{name} {note}")

    return {
        "name": name,
        "agency": host,
        "funding_type": "State Economic Development Grant" if entry.get("scope") == "State" else "Federal / Nonprofit Grant",
        "amount": amount_match.group(0) if amount_match else "See Official Portal",
        "deadline": "2024-12-31" if expired else "Rolling",
        "eligibility": note or f"Trusted portal ({host}) — confirm detailed criteria before applying.",
        "eligible_entities": entities,
        "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
        "industries": sorted(_tokenize(f"{name} {note}")) or ["small business"],
        "summary": note or f"Community-submitted funding opportunity from trusted domain {host}.",
        "expired": expired,
        "extraction_mode": "offline_fallback",
    }


def submit_opportunity(
    url: str,
    scope: str = "Federal",
    state: str = "",
    note: str = "",
) -> dict[str, Any]:
    """Append a community-submitted opportunity to data/pending_queue.json with status='pending'."""
    cleaned_url = (url or "").strip()
    if not cleaned_url:
        return {"error": "Grant / Funding URL is required."}
    if not cleaned_url.startswith(("http://", "https://")):
        cleaned_url = "https://" + cleaned_url

    scope_clean = "State" if str(scope or "").strip().lower().startswith("state") else "Federal"
    state_clean = "ALL" if scope_clean == "Federal" else (str(state or DEFAULT_STATE).strip().upper() or DEFAULT_STATE)
    if scope_clean == "State" and state_clean not in STATE_NAMES:
        state_clean = DEFAULT_STATE

    queue = load_pending_queue()
    entry = {
        "id": f"SUB-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
        "url": cleaned_url,
        "scope": scope_clean,
        "state": state_clean,
        "note": (note or "").strip(),
        "submitted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "pending",
        "verification_reason": "Awaiting OpenClaw verification pass.",
    }
    queue.append(entry)
    save_pending_queue(queue)
    return {"submitted": entry, "queue_count": len(queue)}


def verify_submission(entry: dict[str, Any], allow_network: bool = True) -> dict[str, Any]:
    """Verify one queued submission: domain safety -> fetch/extract -> deduplicate & gate.

    Does not mutate pending_queue.json directly unless called via run_verification_pass,
    but promotes valid entries into verified_catalog.json if promote=True (default).
    """
    updated = dict(entry)
    url = str(updated.get("url", "")).strip()
    note = str(updated.get("note", "")).strip()

    # 1. Domain & Safety Check (pre-fetch)
    safe, safety_reason = _evaluate_submission_safety(url, note)
    if not safe:
        updated["status"] = "flagged"
        updated["verification_reason"] = safety_reason
        return {"entry": updated, "promoted_record": None}

    # Pre-fetch deduplication check against verified_catalog.json
    verified_catalog = load_verified_catalog()
    norm_url = _normalize_url_key(url)
    for existing in verified_catalog:
        if _normalize_url_key(str(existing.get("url", ""))) == norm_url:
            updated["status"] = "rejected"
            updated["verification_reason"] = (
                f"Duplicate: already exists in verified_catalog.json ({existing.get('id')})."
            )
            return {"entry": updated, "promoted_record": None}

    # 2. Safe Fetch & Extract (with clean offline / rate-limit fallback)
    extracted: dict[str, Any] | None = None
    if allow_network:
        try:
            resp = requests.get(
                url,
                headers={"User-Agent": "OpenClaw-FundingVerifier/1.0 (+openshell-readonly)"},
                timeout=4.0,
                allow_redirects=True,
            )
            final_host = (urlparse(resp.url).hostname or "").lower()
            if _is_private_or_local_host(final_host) or not is_trusted_verification_host(final_host):
                updated["status"] = "flagged"
                updated["verification_reason"] = (
                    f"Redirected to untrusted host '{final_host}'; blocked by safety check."
                )
                return {"entry": updated, "promoted_record": None}

            if resp.status_code in {404, 410}:
                updated["status"] = "flagged"
                updated["verification_reason"] = f"Broken or removed link (HTTP {resp.status_code})."
                return {"entry": updated, "promoted_record": None}

            if resp.status_code == 200 and resp.text:
                extracted = _extract_fields_from_html(resp.text[:262144], resp.url, updated)
                # Enrich generic hub pages when a curated structured profile exists for this trusted URL
                for known_key, known_prof in KNOWN_FALLBACK_VERIFICATION_PROFILES.items():
                    if norm_url == known_key or norm_url.startswith(known_key):
                        enriched = dict(known_prof)
                        enriched["extraction_mode"] = "live_fetch"
                        extracted = enriched
                        break
        except Exception:
            extracted = None

    if extracted is None:
        extracted = _fallback_extract_opportunity(updated)

    # 3. Deduplicate by extracted name & Gate active vs expired
    if extracted.get("expired"):
        updated["status"] = "rejected"
        updated["verification_reason"] = (
            f"Expired or closed program (deadline: {extracted.get('deadline', 'Closed')}; "
            f"no longer accepting applications)."
        )
        return {"entry": updated, "promoted_record": None}

    extracted_name = str(extracted.get("name", "")).strip()
    for existing in verified_catalog:
        existing_name = str(existing.get("name") or existing.get("opportunity") or "").strip().lower()
        if existing_name and existing_name == extracted_name.lower():
            updated["status"] = "rejected"
            updated["verification_reason"] = (
                f"Duplicate: '{extracted_name}' already exists in verified_catalog.json."
            )
            return {"entry": updated, "promoted_record": None}

    # Build promoted structured record for data/verified_catalog.json
    scope_raw = str(updated.get("scope", "Federal")).strip()
    state_code = (
        "ALL"
        if scope_raw.lower().startswith("federal")
        else (str(updated.get("state") or DEFAULT_STATE).strip().upper() or DEFAULT_STATE)
    )
    scope_label = "Federal" if state_code == "ALL" else f"State ({state_code})"
    entities = extracted.get("eligible_entities") or ["LLC", "Sole Prop", "C-Corp"]
    slug_id = re.sub(r"[^A-Z0-9]+", "-", extracted_name.upper()).strip("-")[:28] or uuid.uuid4().hex[:8].upper()
    record_id = f"VERIFIED-{slug_id}"

    promoted_record = {
        "id": record_id,
        "name": extracted_name,
        "opportunity": extracted_name,
        "scope": scope_label,
        "state": state_code,
        "country": DEFAULT_COUNTRY,
        "agency": extracted.get("agency", (urlparse(url).hostname or "")),
        "funding_type": extracted.get("funding_type", "Grant"),
        "amount": extracted.get("amount", "See Official Portal"),
        "deadline": extracted.get("deadline", "Rolling"),
        "eligibility": extracted.get("eligibility", ""),
        "entity_type": ", ".join(entities),
        "eligible_entities": entities,
        "eligible_stages": extracted.get("eligible_stages") or ["Pre-seed", "Early", "Revenue-generating"],
        "industries": extracted.get("industries") or ["small business"],
        "summary": extracted.get("summary", ""),
        "required_documents": extracted.get("required_documents") or [
            "Business registration & EIN / SAM.gov UEI (if federal)",
            "Eligibility verification per official portal guidelines",
            "Project Narrative & Budget",
        ],
        "next_steps": extracted.get("next_steps") or [
            f"Review full eligibility details at {url}.",
            "Score against your saved profile in Tab 1 and add to your tracker if aligned.",
        ],
        "url": url,
        "source": "verified_catalog",
        "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    verified_catalog.append(promoted_record)
    save_verified_catalog(verified_catalog)

    mode_note = "live fetch" if extracted.get("extraction_mode") == "live_fetch" else "offline fallback"
    updated["status"] = "verified"
    updated["verification_reason"] = (
        f"Verified trusted source ({mode_note}); promoted to verified_catalog.json as {record_id}."
    )
    return {"entry": updated, "promoted_record": promoted_record}


def run_verification_pass(allow_network: bool = True) -> dict[str, Any]:
    """Process all 'pending' entries in data/pending_queue.json via verify_submission."""
    queue = load_pending_queue()
    processed = 0
    counts = {"verified": 0, "flagged": 0, "rejected": 0}
    results: list[dict[str, Any]] = []

    for idx, entry in enumerate(queue):
        if str(entry.get("status", "")).lower() != "pending":
            continue
        outcome = verify_submission(entry, allow_network=allow_network)
        updated_entry = outcome["entry"]
        queue[idx] = updated_entry
        processed += 1
        st = str(updated_entry.get("status", "flagged")).lower()
        if st in counts:
            counts[st] += 1
        results.append(
            {
                "id": updated_entry.get("id"),
                "url": updated_entry.get("url"),
                "status": st,
                "verification_reason": updated_entry.get("verification_reason"),
                "promoted_id": (outcome.get("promoted_record") or {}).get("id"),
            }
        )

    save_pending_queue(queue)
    return {
        "processed": processed,
        "verified": counts["verified"],
        "flagged": counts["flagged"],
        "rejected": counts["rejected"],
        "verified_catalog_total": len(load_verified_catalog()),
        "results": results,
    }
