# NVIDIA OpenShell Security Policy — US Small Business Funding Researcher & Tracker

This project is designed for **deny-by-default** execution inside **NVIDIA OpenShell** alongside **OpenClaw** (`#openclawchallenge` Workshop Wonders + OpenShell security readiness).

The executable OpenShell v1 policy file lives at [`security/openshell_policy.yaml`](./openshell_policy.yaml).

---

## 1. Security Posture Summary

| Boundary | Policy | Enforcement Mechanism |
|---|---|---|
| **Outbound Network** | **Deny by default.** Allow HTTPS (`443`) only to approved US federal/state funding domains, plus loopback (`127.0.0.1:18789`) for the local OpenClaw Gateway. | OpenShell L7 proxy (`network_policies`) + in-app URL allowlist guard in `agent/config.py` |
| **Filesystem Access** | **Read-only** application code (`/app/app.py`, `/app/agent`, `/app/skills`); **Read/Write strictly restricted to `./data/`** (`business_profile.json`, `funding_tracker.json`, `pending_queue.json`, `verified_catalog.json`, CSV exports). | OpenShell Landlock (`filesystem_policy`) + path containment checks in `agent/tools.py` |
| **Shell Execution** | **Blocked.** Arbitrary shell commands (`bash`, `sh`, `curl`, `wget`, `powershell`, etc.) are not granted egress or write privileges; only the allowlisted Python funding CLI is permitted. | OpenShell `binaries` allowlist + OpenClaw tool scoping (`SKILL.md`) |

---

## 2. Why OpenShell Sandboxing Matters: Untrusted Community Submissions

The **Community Submission Queue (`data/pending_queue.json`)** accepts arbitrary URLs and free-text notes from external users in Tab 2 (*Suggest an Opportunity*). **Handling untrusted user-submitted URLs is the primary reason NVIDIA OpenShell deny-by-default sandboxing is enforced in this architecture:**

1. **SSRF & Arbitrary Egress Prevention:** Without an OS/proxy-level allowlist, an agent asked to verify a submitted URL could be tricked into probing internal network services (`127.0.0.1`, cloud metadata `169.254.169.254`) or exfiltrating local profile/tracker data to attacker-controlled domains (e.g., `*.biz`, webhook endpoints). OpenShell blocks all non-allowlisted outbound connections at the L7 proxy layer before packets leave the sandbox.
2. **Pre-Fetch Domain & Safety Gate (`verify_submission`):** Before any HTTP request is issued, `agent/tools.py` checks domain trust (prioritizing `.gov`, `.edu`, `.org`, and known foundations), blocks private/loopback IPs, and flags suspicious fee/scam cues without ever fetching the page.
3. **Post-Redirect Enforcement:** Even if a trusted domain redirects, both OpenShell's proxy and `verify_submission` re-validate the final destination host so open redirects cannot escape the allowlist.
4. **Prompt Injection & Write Isolation:** Untrusted HTML fetched from submitted pages is parsed only for structured fields (`name`, `amount`, `deadline`, `eligibility`) and never passed to a shell; Landlock restricts all writes strictly to `./data/` so a malicious submission cannot alter application code or personal trackers directly (`pending_queue.json` and `verified_catalog.json` remain cleanly isolated from `funding_tracker.json`).

---

## 3. Approved Funding Domains (Network Allowlist)

### Federal Funding APIs & Portals
- `api.grants.gov` — Grants.gov public search & synopsis endpoints (`POST /v1/api/search2`, `POST /v1/api/fetchOpportunity`)
- `www.grants.gov` — Public opportunity details (read-only)
- `www.sbir.gov` / `api.www.sbir.gov` — SBIR/STTR solicitations (read-only)
- `www.sba.gov` — SBA small business grant & microloan programs (read-only)
- `seedfund.nsf.gov` — NSF America's Seed Fund (read-only)
- `www.mbda.gov` — MBDA Capital Readiness & federal grants (read-only)

### State Economic Development `.gov` Portals (Read-Only)
- `esd.ny.gov` (New York — Empire State Development)
- `calosba.ca.gov` (California — Office of the Small Business Advocate)
- `gov.texas.gov` (Texas Economic Development & Tourism)
- `dceo.illinois.gov` (Illinois Dept. of Commerce & Economic Opportunity)
- `www.mass.gov` (Massachusetts small business grants)
- `www.floridajobs.org` (Florida Commerce)
- Additional state `.gov` domains can be added to `ALLOWED_DOMAIN_SUFFIXES` (`.gov`) and `security/openshell_policy.yaml` without changing agent code.

### Explicitly Blocked
- All non-allowlisted outbound domains (data exfiltration, arbitrary webhooks, paste sites, unverified scrapers).
- Arbitrary subprocess/shell execution outside the project's typed Python funding tools.
- Reads/writes to user home directories, SSH keys, `.env` secrets, or parent directories outside `./data/`.

---

## 3. Applying the Policy with NVIDIA OpenShell

```bash
# 1. Start or attach a sandbox with the baseline policy
openshell sandbox create us-funding-tracker --policy security/openshell_policy.yaml

# 2. Hot-reload policy updates without restarting the sandbox
openshell policy set us-funding-tracker --policy security/openshell_policy.yaml --wait

# 3. Monitor any blocked requests in real time
openshell term
```

---

## 4. Defense-in-Depth Inside Python (`agent/config.py` & `agent/tools.py`)

Even when run locally outside an OpenShell container (e.g., on Windows during rapid evaluation), the Python layer enforces the same invariants:
1. **`assert_allowed_url(url)`** validates every outbound HTTP request against the domain allowlist before `requests` or `urllib` touches the network.
2. **`resolve_data_path(filename)`** resolves paths strictly inside `./data/` and rejects path traversal (`..` or absolute paths outside `./data/`).
3. **No shell interpolation**: OpenClaw CLI calls use argument lists (`subprocess.run([...], shell=False)`) with strict timeouts.
