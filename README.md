<div align="center">

<img src="assets/openclaw-icon.png" alt="OpenClaw Logo" width="110" />

# US Small Business Funding Researcher & Tracker

**Discover, score, verify, brief, and track US Federal & State small business funding opportunities — powered by OpenClaw, Gradio, and NVIDIA OpenShell.**

Built for `#openclawchallenge` (**Workshop Wonders** track, with **NVIDIA OpenShell** security readiness)

<p>
  <a href="https://openclaw.ai"><img src="https://img.shields.io/badge/Powered%20by-OpenClaw-E63946?style=for-the-badge" alt="OpenClaw" /></a>
  <a href="security/openshell_policy.md"><img src="https://img.shields.io/badge/Security-NVIDIA%20OpenShell-76B900?style=for-the-badge&logo=nvidia&logoColor=white" alt="NVIDIA OpenShell" /></a>
  <a href="https://www.gradio.app"><img src="https://img.shields.io/badge/UI-Gradio-FF7C00?style=for-the-badge&logo=gradio&logoColor=white" alt="Gradio" /></a>
  <a href="https://www.python.org"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" /></a>
</p>
<p>
  <a href="https://huggingface.co/spaces"><img src="https://img.shields.io/badge/Deploy-Hugging%20Face%20Spaces-FFD21E?style=flat-square&logo=huggingface&logoColor=black" alt="Hugging Face Spaces Ready" /></a>
  <a href="https://www.grants.gov"><img src="https://img.shields.io/badge/API-Grants.gov%20v1-1B4965?style=flat-square" alt="Grants.gov Public API" /></a>
  <a href="https://www.sbir.gov"><img src="https://img.shields.io/badge/Sources-SBIR.gov%20%7C%20SBA.gov%20%7C%20State%20.gov-2A9D8F?style=flat-square" alt="SBIR SBA State Portals" /></a>
  <a href="https://openrouter.ai"><img src="https://img.shields.io/badge/LLM%20Tool%20Loop-OpenRouter%20%7C%20Nemotron%20%2F%20Gemma-412991?style=flat-square" alt="OpenRouter Free Tool-Calling Models" /></a>
  <a href="https://docs.astral.sh/uv/"><img src="https://img.shields.io/badge/Deps-uv%20compatible-DE5FE9?style=flat-square&logo=uv&logoColor=white" alt="uv compatible" /></a>
  <a href="tests/test_agent_loop.py"><img src="https://img.shields.io/badge/Tests-pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white" alt="pytest" /></a>
</p>

</div>

---

## Demo & Screenshots

<div align="center">
  <img src="assets/demo.gif" alt="US Small Business Funding Researcher & Tracker Demo Walkthrough" width="900" />
  <br />
  <sub>Full 1280×800 HD walkthrough video: <a href="assets/demo.mp4"><code>assets/demo.mp4</code></a></sub>
</div>

<details>
<summary><strong>View Individual UI Screenshots (Tab 1 & Tab 2)</strong></summary>

| Business Profile & Settings (US-NY / Voice AI / MWBE) | Tab 2 — OpenClaw Verification Pass (Global NY STEP 13) |
|---|---|
| ![Profile Settings](assets/screenshots/01_home_settings.png) | ![Verification Pass](assets/screenshots/03_verification_pass.png) |
| **Newly Verified NY Grants Query** | **Auto-Synced Full-Width Tracker (`Drafting`)** |
| ![Verified NY Grants](assets/screenshots/04_new_verified_ny_grants.png) | ![Live Tracker Update](assets/screenshots/06_add_step13_tracker.png) |

</details>

---

## Overview

Finding non-dilutive capital as a small business owner means juggling scattered federal portals, state economic development sites, private foundations, and eligibility fine print.

**US Small Business Funding Researcher & Tracker** combines an **OpenClaw** autonomous research & verification agent with a clean two-tab **Gradio** workspace:

- **Tab 1 — Research & Track:** Configure your business profile (`US` + selectable state, entity type, stage, industry keywords), chat with OpenClaw to search federal/state/verified grants, score eligibility (0–100) with matched criteria and disqualifiers, generate actionable briefs, and manage a live local funding tracker with one-click CSV export.
- **Tab 2 — Suggest an Opportunity:** Community submission queue (`data/pending_queue.json`) where users can suggest funding URLs without cluttering your private chat or touching your personal tracker. Clicking **Run Verification Pass** triggers OpenClaw to run domain safety checks, extract structured fields, deduplicate, and promote valid opportunities into `data/verified_catalog.json`.

---

## How OpenClaw Does the Meaningful Work

OpenClaw operates through a bundled AgentSkill ([`skills/us-funding-researcher/SKILL.md`](skills/us-funding-researcher/SKILL.md)) and scoped Python tools (`agent/tools.py` & `agent/cli.py`):

| Tool | Responsibility |
|---|---|
| `search_us_grants(query, state, scope)` | Queries the live **Grants.gov** public API (`POST https://api.grants.gov/v1/api/search2`, no API key required) and blends curated US Federal/State grants with community-verified entries in `data/verified_catalog.json`. Includes an offline/rate-limit fallback. |
| `score_eligibility(opportunity, business_profile)` | Scores fit **0–100** across Geography, Entity Type, Stage, and Industry Keywords, flagging hard disqualifiers (e.g., state mismatch or nonprofit-only requirements). |
| `manage_tracker(action, item)` | Executes `list`, `add`, `update_status` (`Researching`, `Shortlisted`, `Drafting`, `Submitted`), and `remove` on `data/funding_tracker.json`. Every chat turn refreshes the UI table automatically. |
| `generate_brief(opportunity_id)` | Produces a structured brief with eligibility highlights, required documents, deadline urgency, and next steps. |
| `verify_submission(entry)` / `run_verification_pass()` | Vets `pending` submissions in `data/pending_queue.json`: enforces `.gov`/`.edu`/`.org`/known-foundation trust checks & SSRF blocks, safely fetches & extracts fields (with offline fallback), deduplicates against `data/verified_catalog.json`, and gates active vs. expired programs. |
| `remove_submission(target)` | Removes a community submission from `data/pending_queue.json` by exact submission ID or URL through the scoped CLI/agent tools. |

---

## Project Structure

```text
us-funding-tracker/
├── app.py                              # Two-tab Gradio (gr.Blocks) frontend
├── assets/
│   └── openclaw-icon.png               # OpenClaw mascot icon
├── agent/
│   ├── config.py                       # Extensible country/state registry & OpenShell-aligned guards
│   ├── catalog.py                      # Curated US Federal & State starter/offline catalog
│   ├── tools.py                        # Search, eligibility scoring, tracker CRUD, brief & verification tools
│   ├── cli.py                          # Scoped JSON CLI surface invoked by OpenClaw skill
│   └── openclaw_agent.py               # OpenClaw Gateway/CLI + LLM tool loop + offline orchestrator
├── skills/
│   └── us-funding-researcher/
│       └── SKILL.md                    # Native OpenClaw AgentSkill definition
├── data/
│   ├── business_profile.json           # Starter US / NY early-stage tech LLC profile
│   ├── funding_tracker.json            # Personal tracker (2 sample entries; isolated from community queue)
│   ├── pending_queue.json              # Community submission staging queue (3 seeded demo items)
│   └── verified_catalog.json           # Shared catalog of 12 verified real-world funding opportunities
├── security/
│   ├── openshell_policy.yaml           # Deny-by-default NVIDIA OpenShell v1 network + Landlock policy
│   └── openshell_policy.md             # Threat model & OpenShell sandbox enforcement guide
├── tests/
│   └── test_agent_loop.py              # Automated pytest suite (security, search/score/save/brief, queue)
└── requirements.txt                    # uv / pip compatible dependencies
```

---

## Quick Start (for Challenge Judges)

### 1. Install Dependencies (`uv` or `pip`)
```bash
# Using uv (recommended)
uv venv && uv pip install -r requirements.txt

# Or using standard pip
pip install -r requirements.txt
```

### 2. Run Locally (or Instant Public Share Link)
```bash
# Local only (http://127.0.0.1:7860)
python app.py

# Instant temporary public Gradio share URL
GRADIO_SHARE=true python app.py
```

### 3. Deploy Permanently to Hugging Face Spaces
Use the included deployment helper (`deploy_hf_space.py`), which automatically adds the Gradio 6 Spaces YAML metadata during upload while keeping this GitHub README clean:

```bash
export HF_TOKEN=hf_your_write_token
python deploy_hf_space.py --repo nadinev6/us-funding-tracker
```

### 4. OpenClaw Runtime Modes (`OPENCLAW_MODE`)
In default `OPENCLAW_MODE=auto`, the app detects and uses the best available backend automatically:

To keep the app separate from an existing OpenClaw Gateway (for example, one also serving WhatsApp), set `OPENCLAW_MODE=llm_api` in `.env`. This bypasses the Gateway and uses the configured OpenAI-compatible API directly.

1. **OpenClaw Gateway (Recommended):** Start the local gateway in a second terminal:
   ```bash
   openclaw gateway --port 18789
   ```
   Chat turns and verification passes route directly through `openclaw agent --session-id ... --json` using [`skills/us-funding-researcher/SKILL.md`](skills/us-funding-researcher/SKILL.md).
2. **OpenClaw Embedded Local CLI:** Run embedded OpenClaw with your configured provider keys:
   ```bash
   OPENCLAW_MODE=openclaw_local python app.py
   ```
3. **OpenRouter Free Tool-Calling Models (Recommended Zero-Cost Cloud LLM):** Copy `.env.example` to `.env` and add your `OPENROUTER_API_KEY`:
   ```bash
   cp .env.example .env
   # Uses nvidia/nemotron-3.5-lightning:free (with automatic :free fallbacks)
   python app.py
   ```
   *(Supports any OpenAI-compatible API via `OPENCLAW_API_URL` and `OPENCLAW_MODEL`.)*
4. **Zero-Key / Offline Demo Mode:** Runs the exact same typed Python tools locally with zero API keys required so judges can evaluate every workflow immediately.

---

## Demo Walkthrough

### Tab 1 — Research & Track
1. Open **Business Profile & Settings**, confirm `Country: US`, `State: NY`, `Entity Type: LLC`, `Stage: Early`, and click **Save Profile**.
2. Ask the OpenClaw chatbot:
   - `"Find federal or NY tech grants closing soon"`
   - `"Score the top 3 against my profile"`
   - `"Add #1 to my tracker as Drafting"` *(the right-hand table updates automatically)*
   - `"Generate a brief for #1"`
3. Click **Export CSV** on the right panel to download `data/funding_tracker_export.csv`.

### Tab 2 — Suggest an Opportunity (Community Queue & Verification)
1. Inspect the **Queue Status** table — `data/pending_queue.json` comes pre-seeded with 3 demo items:
   - `https://www.mbda.gov/grants/capital-readiness-program` -> **`verified`** (promoted to `data/verified_catalog.json`)
   - `https://www.sba.gov/funding-programs/grants/shuttered-venue-operators-grant` -> **`rejected`** (closed/expired program)
   - `https://free-instant-smallbiz-cash.biz/apply-now` -> **`flagged`** (untrusted domain + fee cues, blocked without fetching)
2. Optionally submit `https://esd.ny.gov/ny-ventures` to see duplicate detection against `data/verified_catalog.json`.
3. Click **Run Verification Pass**, then switch back to **Tab 1** and search `"MBDA capital readiness grant"` — the newly promoted opportunity now appears in researcher results without ever touching your personal tracker.

---

## NVIDIA OpenShell Security Readiness

Accepting untrusted user-submitted URLs in Tab 2 is the primary reason **NVIDIA OpenShell** deny-by-default sandboxing is built into this project. See [`security/openshell_policy.md`](security/openshell_policy.md) and [`security/openshell_policy.yaml`](security/openshell_policy.yaml):

- **Network Allowlist:** Outbound HTTPS (`443`) read-only access restricted to approved funding domains (`api.grants.gov`, `sbir.gov`, `sba.gov`, `seedfund.nsf.gov`, `mbda.gov`, state `.gov` portals) + loopback `127.0.0.1:18789` for local OpenClaw Gateway.
- **Filesystem Isolation:** Landlock read-only code directories; read/write strictly limited to `./data/`.
- **Defense-in-Depth:** `agent/config.py` and `agent/tools.py` enforce URL allowlists, private-IP SSRF blocking, post-redirect host re-checking, and `./data/` path containment even when running locally outside an OpenShell container.

```bash
openshell sandbox create us-funding-tracker --policy security/openshell_policy.yaml
openshell policy set us-funding-tracker --policy security/openshell_policy.yaml --wait
```

---

## Testing

```bash
# Run full automated test suite
pytest tests/test_agent_loop.py -v

# Exercise the scoped OpenClaw CLI directly
python -m agent.cli search --query "women microgrant" --state NY --scope all --limit 4
python -m agent.cli score --target top3
python -m agent.cli verify-queue
```
