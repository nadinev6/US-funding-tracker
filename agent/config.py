"""Configuration, extensible country/state registry, and OpenShell-aligned guards."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SKILLS_DIR = BASE_DIR / "skills"
SECURITY_DIR = BASE_DIR / "security"

PROFILE_PATH = DATA_DIR / "business_profile.json"
TRACKER_PATH = DATA_DIR / "funding_tracker.json"
PENDING_QUEUE_PATH = DATA_DIR / "pending_queue.json"
VERIFIED_CATALOG_PATH = DATA_DIR / "verified_catalog.json"
SEARCH_CACHE_PATH = DATA_DIR / ".last_search_results.json"
EXPORT_CSV_PATH = DATA_DIR / "funding_tracker_export.csv"

US_STATES: list[str] = [
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL",
    "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME",
    "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH",
    "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI",
    "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI",
    "WY",
]

STATE_NAMES: dict[str, str] = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii",
    "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine",
    "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska",
    "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio",
    "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island",
    "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}

# Extensible country registry (default US; easy to add CA, UK, etc. later)
COUNTRY_CONFIG: dict[str, dict] = {
    "US": {
        "name": "United States",
        "regions": US_STATES,
        "default_region": "NY",
        "currency": "USD",
        "federal_api": "https://api.grants.gov/v1/api/search2",
        "fetch_opportunity_api": "https://api.grants.gov/v1/api/fetchOpportunity",
    },
}

DEFAULT_COUNTRY = "US"
DEFAULT_STATE = "NY"

ENTITY_TYPES: list[str] = ["LLC", "Sole Prop", "C-Corp", "Nonprofit"]
STAGES: list[str] = ["Pre-seed", "Early", "Revenue-generating"]
TRACKER_STATUSES: list[str] = ["Researching", "Shortlisted", "Drafting", "Submitted"]
QUEUE_STATUSES: list[str] = ["pending", "verified", "flagged", "rejected"]

# Trusted domain rules for Community Submission verification
TRUSTED_VERIFICATION_SUFFIXES: tuple[str, ...] = (".gov", ".edu", ".org")
KNOWN_FOUNDATION_HOSTS: set[str] = {
    "kauffman.org",
    "www.kauffman.org",
    "lisc.org",
    "www.lisc.org",
    "fordfoundation.org",
    "www.fordfoundation.org",
    "gatesfoundation.org",
    "www.gatesfoundation.org",
    "rwjf.org",
    "www.rwjf.org",
    "helloalice.com",
    "www.helloalice.com",
    "ifundwomen.com",
    "www.ifundwomen.com",
    "freedfellowship.com",
    "www.freedfellowship.com",
    "kaporcapital.com",
    "www.kaporcapital.com",
    "heragenda.com",
    "www.heragenda.com",
    "hersuitespot.com",
    "www.hersuitespot.com",
    "att.com",
    "www.att.com",
    "kickstarter.com",
    "www.kickstarter.com",
    "nase.org",
    "www.nase.org",
    "fuzehub.com",
    "www.fuzehub.com",
}
SUSPICIOUS_TLDS: tuple[str, ...] = (".biz", ".xyz", ".top", ".click", ".tk", ".ml", ".ga", ".cf", ".gq")
SUSPICIOUS_KEYWORDS: tuple[str, ...] = (
    "processing fee",
    "application fee",
    "guaranteed grant",
    "instant cash",
    "free-instant",
    "wire transfer",
    "pay to unlock",
    "crypto bonus",
    "no-eligibility-check",
)

# Defense-in-depth domain allowlist mirroring security/openshell_policy.yaml
ALLOWED_EXACT_HOSTS: set[str] = {
    "api.grants.gov",
    "www.grants.gov",
    "grants.gov",
    "www.sbir.gov",
    "sbir.gov",
    "api.www.sbir.gov",
    "www.sba.gov",
    "sba.gov",
    "seedfund.nsf.gov",
    "www.floridajobs.org",
    "esd.ny.gov",
    "calosba.ca.gov",
    "gov.texas.gov",
    "dceo.illinois.gov",
    "www.mass.gov",
}
ALLOWED_DOMAIN_SUFFIXES: tuple[str, ...] = (".gov",)


def assert_allowed_url(url: str) -> str:
    """Validate that an outbound HTTP URL targets only OpenShell-allowlisted domains."""
    parsed = urlparse(url)
    if parsed.scheme not in {"https", "http"}:
        raise PermissionError(f"Blocked URL scheme '{parsed.scheme}': {url}")
    host = (parsed.hostname or "").lower()
    if host in ALLOWED_EXACT_HOSTS or any(host.endswith(sfx) for sfx in ALLOWED_DOMAIN_SUFFIXES):
        return url
    raise PermissionError(
        f"Outbound request blocked by OpenShell allowlist policy: host '{host}' is not permitted."
    )


def is_trusted_verification_host(host: str) -> bool:
    """Return True if host matches trusted .gov/.edu/.org or known foundation domains."""
    h = (host or "").strip().lower()
    if not h or "." not in h:
        return False
    if h in ALLOWED_EXACT_HOSTS or h in KNOWN_FOUNDATION_HOSTS:
        return True
    return any(h.endswith(sfx) for sfx in TRUSTED_VERIFICATION_SUFFIXES)


def resolve_data_path(filename: str) -> Path:
    """Ensure every file read/write remains strictly inside ./data/."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    candidate = (DATA_DIR / filename).resolve()
    data_root = DATA_DIR.resolve()
    if candidate != data_root and data_root not in candidate.parents:
        raise PermissionError(
            f"Filesystem access blocked by policy: '{filename}' escapes ./data/."
        )
    return candidate
