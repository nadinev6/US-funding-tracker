"""OpenClaw researcher agent wrapper with Gateway/CLI, LLM tool-loop, and local fallback."""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import uuid
from typing import Any

from .config import BASE_DIR, SKILLS_DIR, STATE_NAMES, TRACKER_STATUSES
from .tools import (
    format_human_date,
    generate_brief,
    load_business_profile,
    load_last_search_results,
    load_pending_queue,
    load_tracker,
    manage_tracker,
    remove_submission,
    run_verification_pass,
    score_eligibility,
    search_us_grants,
)

SKILL_PATH = SKILLS_DIR / "us-funding-researcher" / "SKILL.md"
OPENROUTER_DEFAULT_URL = "https://openrouter.ai/api/v1"
OPENROUTER_FREE_FALLBACKS: list[str] = [
    "nvidia/nemotron-3.5-lightning:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "openrouter/free",
]


def _load_local_dotenv() -> None:
    """Load key=value pairs from project .env without requiring python-dotenv."""
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and val and key not in os.environ:
                os.environ[key] = val
    except OSError:
        pass


_load_local_dotenv()

TOOL_DEFINITIONS_OPENAI: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_us_grants",
            "description": (
                "Search US federal (Grants.gov API + SBIR/SBA) and state small business "
                "funding opportunities. Saves numbered results (#1, #2, ...) for follow-ups."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Funding keywords, e.g. 'AI tech grants closing soon'."},
                    "state": {"type": "string", "description": "Two-letter US state code, e.g. 'NY'."},
                    "scope": {"type": "string", "enum": ["all", "federal", "state"], "default": "all"},
                    "limit": {"type": "integer", "default": 8},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "score_eligibility",
            "description": (
                "Evaluate eligibility (0-100 fit score, matched criteria, potential disqualifiers) "
                "for an opportunity ID or '#1' rank against the saved business profile."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "opportunity": {"type": "string", "description": "Opportunity ID, '#1' rank, or title substring."},
                },
                "required": ["opportunity"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "manage_tracker",
            "description": "List, add, update_status, or remove opportunities in data/funding_tracker.json.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "add", "update_status", "remove"]},
                    "target": {"type": "string", "description": "Opportunity ID, '#1' rank, or title substring."},
                    "status": {"type": "string", "enum": TRACKER_STATUSES},
                    "notes": {"type": "string"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_brief",
            "description": "Generate a concise funding brief of required documents, deadlines, and next steps.",
            "parameters": {
                "type": "object",
                "properties": {
                    "opportunity_id": {"type": "string", "description": "Opportunity ID, '#1' rank, or title substring."},
                },
                "required": ["opportunity_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "verify_pending_queue",
            "description": (
                "Run OpenClaw verification across all pending entries in data/pending_queue.json: "
                "domain safety check, fetch/extract, deduplicate against verified_catalog.json, and promote valid entries."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remove_submission",
            "description": "Remove one entry from data/pending_queue.json by exact submission ID or exact URL.",
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Exact submission ID (for example SUB-20261224-ABC123) or exact URL."},
                },
                "required": ["target"],
            },
        },
    },
]


def _is_gateway_reachable(host: str = "127.0.0.1", port: int = 18789, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _extract_state_from_text(text: str, default_state: str) -> str:
    lowered = text.lower()
    # Check full state names first
    for code, name in STATE_NAMES.items():
        if re.search(rf"\b{re.escape(name.lower())}\b", lowered):
            return code
    # Check explicit two-letter uppercase state codes in original text (avoid false positives like "in", "or", "me")
    ambiguous = {"IN", "OR", "ME", "OK", "HI", "DE", "AL", "ID", "LA", "OH", "PA"}
    for match in re.findall(r"\b([A-Z]{2})\b", text):
        if match in STATE_NAMES and match not in ambiguous:
            return match
    # Also accept common explicit mentions like "state ny" or "in ca"
    m = re.search(r"\b(?:state|in|for)\s+([a-zA-Z]{2})\b", text)
    if m:
        cand = m.group(1).upper()
        if cand in STATE_NAMES:
            return cand
    return default_state


def _extract_scope_from_text(text: str) -> str:
    lowered = text.lower()
    has_fed = any(w in lowered for w in ("federal", "sbir", "sttr", "sba", "grants.gov", "nsf", "doe", "nih", "dod"))
    has_state = bool(re.search(r"\bstate\b", lowered)) or any(
        re.search(rf"\b{re.escape(name.lower())}\b", lowered) for name in STATE_NAMES.values()
    ) or bool(re.search(r"\b(NY|CA|TX|MA|IL|FL|WA|CO|NJ|PA|GA|VA|NC)\b", text))
    if has_fed and not has_state:
        return "federal"
    if has_state and not has_fed:
        return "state"
    return "all"


def _extract_status_from_text(text: str, default: str = "Researching") -> str:
    lowered = text.lower()
    if "submit" in lowered:
        return "Submitted"
    if "draft" in lowered:
        return "Drafting"
    if "shortlist" in lowered:
        return "Shortlisted"
    if "research" in lowered:
        return "Researching"
    return default


def _extract_target_ref(text: str) -> str | None:
    # Look for explicit "#1" or "number 1" or "option 1"
    m = re.search(r"#\s*(\d+)", text)
    if m:
        return f"#{m.group(1)}"
    m = re.search(r"\b(?:item|option|number|grant|opportunity|row)\s*(\d+)\b", text, re.I)
    if m:
        return f"#{m.group(1)}"
    # Look for explicit IDs like NSF-SBIR-PHASE1-2027 or GRANTSGOV-12345
    m = re.search(r"\b([A-Z]{2,}-[A-Z0-9-]{3,})\b", text)
    if m:
        return m.group(1)
    return None


def _extract_submission_target(text: str) -> str | None:
    submission_id = re.search(r"\bSUB-\d{8}-[A-Z0-9]+\b", text, re.I)
    if submission_id:
        return submission_id.group(0)
    url = re.search(r"https?://[^\s<>]+", text, re.I)
    if url:
        return url.group(0).rstrip(".,);]")
    return None


class FundingResearcherAgent:
    """OpenClaw-powered US Small Business Funding Researcher agent."""

    def __init__(self, mode: str | None = None, session_id: str | None = None) -> None:
        self.mode = (mode or os.getenv("OPENCLAW_MODE", "auto")).strip().lower()
        self.session_id = session_id or f"us-funding-{uuid.uuid4().hex[:8]}"
        self.gateway_host = os.getenv("OPENCLAW_GATEWAY_HOST", "127.0.0.1")
        self.gateway_port = int(os.getenv("OPENCLAW_GATEWAY_PORT", "18789"))
        self.openclaw_bin = shutil.which("openclaw")
        self.last_backend_used = "initializing"
        self.last_tool_trace: list[str] = []

    def _resolve_llm_config(self) -> dict[str, Any] | None:
        """Resolve active OpenAI-compatible LLM config, preferring OpenRouter when configured."""
        _load_local_dotenv()
        openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        openai_key = os.getenv("OPENAI_API_KEY", "").strip()
        custom_url = os.getenv("OPENCLAW_API_URL", "").strip() or os.getenv("OPENAI_BASE_URL", "").strip()
        configured_model = os.getenv("OPENCLAW_MODEL", "").strip() or os.getenv("OPENAI_MODEL", "").strip()

        if openrouter_key:
            primary_model = configured_model or OPENROUTER_FREE_FALLBACKS[0]
            models = [primary_model] + [m for m in OPENROUTER_FREE_FALLBACKS if m != primary_model]
            return {
                "provider": "OpenRouter",
                "api_key": openrouter_key,
                "base_url": custom_url or OPENROUTER_DEFAULT_URL,
                "models": models,
                "default_headers": {
                    "HTTP-Referer": "https://github.com/nadinev6/US-funding-tracker",
                    "X-Title": "US Small Business Funding Researcher & Tracker",
                },
            }

        if openai_key or custom_url:
            return {
                "provider": "OpenAI-Compatible API" if custom_url else "OpenAI",
                "api_key": openai_key or os.getenv("OPENCLAW_API_KEY") or "openclaw-local",
                "base_url": custom_url or None,
                "models": [configured_model or "gpt-4o-mini"],
                "default_headers": {},
            }
        return None

    def get_backend_status(self) -> dict[str, Any]:
        """Return live availability status for OpenClaw Gateway, CLI, and LLM APIs."""
        gateway_up = _is_gateway_reachable(self.gateway_host, self.gateway_port)
        llm_cfg = self._resolve_llm_config()
        has_llm = llm_cfg is not None

        if self.mode == "openclaw_gateway" or (self.mode == "auto" and self.openclaw_bin and gateway_up):
            active = "OpenClaw Gateway (ws://127.0.0.1:18789)"
        elif self.mode == "openclaw_local" and self.openclaw_bin:
            active = "OpenClaw Embedded CLI (--local)"
        elif self.mode == "llm_api" or (self.mode == "auto" and has_llm):
            provider = llm_cfg["provider"] if llm_cfg else "LLM API"
            model_name = llm_cfg["models"][0] if llm_cfg else "auto"
            active = f"OpenClaw Tool Loop ({provider} · {model_name})"
        else:
            active = "Local Tool Orchestrator (Offline / Zero-Key Ready)"

        return {
            "configured_mode": self.mode,
            "active_backend": active,
            "openclaw_cli_installed": bool(self.openclaw_bin),
            "openclaw_gateway_running": gateway_up,
            "llm_api_configured": has_llm,
            "llm_provider": llm_cfg["provider"] if llm_cfg else None,
            "llm_model": llm_cfg["models"][0] if llm_cfg else None,
            "session_id": self.session_id,
        }

    def run_queue_verification(self, allow_network: bool = True) -> dict[str, Any]:
        """Trigger OpenClaw (when available) or local tool verifier to process all pending queue items."""
        pending_before = [
            e for e in load_pending_queue() if str(e.get("status", "")).lower() == "pending"
        ]
        if not pending_before:
            return {
                "processed": 0,
                "verified": 0,
                "flagged": 0,
                "rejected": 0,
                "backend": self.get_backend_status()["active_backend"],
                "summary": "No pending submissions in `data/pending_queue.json`.",
            }

        status = self.get_backend_status()
        backend_used = "local_tools"

        # If OpenClaw Gateway or explicit local CLI is active, ask OpenClaw to run `python -m agent.cli verify-queue`
        if (
            self.mode in {"openclaw_gateway", "openclaw_local"}
            or (self.mode == "auto" and status["openclaw_cli_installed"] and status["openclaw_gateway_running"])
        ):
            use_local = self.mode == "openclaw_local" or not status["openclaw_gateway_running"]
            oc_out = self._run_via_openclaw_cli(
                "Run `python -m agent.cli verify-queue` to verify all pending entries in data/pending_queue.json "
                "and report how many were verified, flagged, or rejected.",
                use_local=use_local,
            )
            remaining = [
                e for e in load_pending_queue() if str(e.get("status", "")).lower() == "pending"
            ]
            if oc_out is not None and len(remaining) < len(pending_before):
                backend_used = "openclaw_local" if use_local else "openclaw_gateway"
                # Reconstruct exact counts from updated pending_queue.json
                after_map = {str(e.get("id")): e for e in load_pending_queue()}
                counts = {"verified": 0, "flagged": 0, "rejected": 0}
                for item in pending_before:
                    updated = after_map.get(str(item.get("id")), {})
                    st = str(updated.get("status", "")).lower()
                    if st in counts:
                        counts[st] += 1
                processed = sum(counts.values())
                return {
                    "processed": processed,
                    "verified": counts["verified"],
                    "flagged": counts["flagged"],
                    "rejected": counts["rejected"],
                    "backend": backend_used,
                    "summary": (
                        f"OpenClaw (`{backend_used}`) processed **{processed}** pending submission(s): "
                        f"**{counts['verified']} verified** (promoted to `data/verified_catalog.json`), "
                        f"**{counts['flagged']} flagged**, **{counts['rejected']} rejected**."
                    ),
                }

        # Deterministic local verification fallback (runs exact same verify_submission pipeline)
        res = run_verification_pass(allow_network=allow_network)
        return {
            **res,
            "backend": backend_used,
            "summary": (
                f"Verification pass (`{backend_used}`) processed **{res['processed']}** pending submission(s): "
                f"**{res['verified']} verified** (promoted to `data/verified_catalog.json`), "
                f"**{res['flagged']} flagged**, **{res['rejected']} rejected**."
            ),
        }

    def run_turn(
        self,
        user_message: str,
        chat_history: list[dict[str, str]] | None = None,
        allow_network: bool = True,
    ) -> dict[str, Any]:
        """Execute one researcher turn and return reply markdown + tool trace."""
        self.last_tool_trace = []
        message = (user_message or "").strip()
        if not message:
            return {
                "reply": "Ask me to search US federal or state grants, score eligibility, manage your tracker, or generate a funding brief.",
                "backend": self.last_backend_used,
                "tool_trace": [],
            }

        status = self.get_backend_status()

        # 1. OpenClaw Gateway or OpenClaw Embedded Local CLI
        if (
            self.mode == "openclaw_gateway"
            or self.mode == "openclaw_local"
            or (self.mode == "auto" and status["openclaw_cli_installed"] and status["openclaw_gateway_running"])
        ):
            use_local = self.mode == "openclaw_local" or not status["openclaw_gateway_running"]
            oc_reply = self._run_via_openclaw_cli(message, use_local=use_local)
            if oc_reply is not None:
                self.last_backend_used = "openclaw_local" if use_local else "openclaw_gateway"
                return {
                    "reply": oc_reply,
                    "backend": self.last_backend_used,
                    "tool_trace": self.last_tool_trace,
                }

        # 2. LLM Tool-Calling Loop (OpenRouter / OpenClaw-compatible API / OpenAI)
        if self.mode == "llm_api" or (self.mode == "auto" and status["llm_api_configured"]):
            llm_reply, used_model = self._run_via_openai_tool_loop(
                message, chat_history or [], allow_network=allow_network
            )
            if llm_reply is not None:
                self.last_backend_used = used_model or "llm_tool_loop"
                return {
                    "reply": llm_reply,
                    "backend": self.last_backend_used,
                    "tool_trace": self.last_tool_trace,
                }

        # 3. Deterministic Local Tool Orchestrator (always available offline/zero-key)
        self.last_backend_used = "local_tools"
        reply = self._run_local_orchestrator(message, allow_network=allow_network)
        return {
            "reply": reply,
            "backend": self.last_backend_used,
            "tool_trace": self.last_tool_trace,
        }

    # ------------------------------------------------------------------
    # Backend 1: Native OpenClaw CLI / Gateway
    # ------------------------------------------------------------------

    def _run_via_openclaw_cli(self, user_message: str, use_local: bool = False) -> str | None:
        if not self.openclaw_bin:
            return None

        profile = load_business_profile()
        skill_text = SKILL_PATH.read_text(encoding="utf-8") if SKILL_PATH.exists() else ""
        wrapped_prompt = (
            f"Workspace directory: {BASE_DIR}\n"
            f"Saved Business Profile ({BASE_DIR / 'data' / 'business_profile.json'}):\n"
            f"{json.dumps(profile, indent=2)}\n\n"
            f"Follow the us-funding-researcher skill rules below and use `python -m agent.cli` "
            f"from `{BASE_DIR}` to perform all searches, scoring, tracker updates, and briefs.\n\n"
            f"{skill_text}\n\n"
            f"User request: {user_message}"
        )

        cmd = [
            self.openclaw_bin,
            "agent",
            "--session-id",
            self.session_id,
            "--message",
            wrapped_prompt,
            "--json",
            "--timeout",
            "90",
        ]
        if use_local:
            cmd.insert(2, "--local")

        self.last_tool_trace.append(f"openclaw agent ({'local' if use_local else 'gateway'})")
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(BASE_DIR),
                capture_output=True,
                text=True,
                timeout=95,
                shell=False,
            )
            if proc.returncode != 0:
                self.last_tool_trace.append(f"openclaw fallback (exit {proc.returncode})")
                return None
            stdout = proc.stdout.strip()
            if not stdout:
                return None
            # Extract JSON payload (OpenClaw may emit a banner or log line before JSON)
            parsed = self._parse_openclaw_json(stdout)
            if isinstance(parsed, dict):
                for key in ("reply", "text", "content", "output", "message"):
                    val = parsed.get(key)
                    if isinstance(val, str) and val.strip():
                        return val.strip()
                payloads = parsed.get("payloads") or (parsed.get("result") or {}).get("payloads")
                if isinstance(payloads, list):
                    texts = [str(p.get("text", "")).strip() for p in payloads if isinstance(p, dict) and p.get("text")]
                    if texts:
                        return "\n\n".join(texts)
            return stdout
        except (subprocess.TimeoutExpired, OSError):
            self.last_tool_trace.append("openclaw fallback (timeout/error)")
            return None

    @staticmethod
    def _parse_openclaw_json(stdout: str) -> dict[str, Any] | None:
        try:
            return json.loads(stdout)
        except json.JSONDecodeError:
            start = stdout.find("{")
            end = stdout.rfind("}")
            if start != -1 and end > start:
                try:
                    return json.loads(stdout[start : end + 1])
                except json.JSONDecodeError:
                    return None
        return None

    # ------------------------------------------------------------------
    # Backend 2: LLM Function-Calling Loop (OpenClaw HTTP / OpenAI)
    # ------------------------------------------------------------------

    def _run_via_openai_tool_loop(
        self,
        user_message: str,
        chat_history: list[dict[str, str]],
        allow_network: bool = True,
    ) -> tuple[str | None, str | None]:
        if not allow_network:
            return None, None
        try:
            from openai import OpenAI
        except ImportError:
            return None, None

        llm_cfg = self._resolve_llm_config()
        if not llm_cfg:
            return None, None

        client_kwargs: dict[str, Any] = {"api_key": llm_cfg["api_key"]}
        if llm_cfg.get("base_url"):
            client_kwargs["base_url"] = llm_cfg["base_url"]
        if llm_cfg.get("default_headers"):
            client_kwargs["default_headers"] = llm_cfg["default_headers"]
        client = OpenAI(**client_kwargs)

        profile = load_business_profile()
        system_prompt = (
            "You are an OpenClaw US Small Business Funding Researcher & Tracker agent. "
            "Always use the provided tools to search US federal/state grants, score eligibility "
            "against the saved business profile, manage data/funding_tracker.json, and generate briefs. "
            "Never fabricate deadlines or tracker updates without calling the tool. "
            "Format each opportunity as a clean scannable card with a '### #N. Title' heading, "
            "a '**Fit Score:** ... · [Official Portal](url)' line, short bullet points for Amount, "
            "human-readable Deadline (e.g. June 30, 2027), and Type/Scope, separated by '---' dividers. "
            "Avoid backticks around normal values like dates, states, or statuses.\n\n"
            f"Current Business Profile:\n{json.dumps(profile, indent=2)}"
        )

        base_messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for turn in chat_history[-6:]:
            role = turn.get("role")
            content = turn.get("content")
            if role in {"user", "assistant"} and isinstance(content, str):
                base_messages.append({"role": role, "content": content})
        base_messages.append({"role": "user", "content": user_message})

        for model in llm_cfg["models"]:
            messages = list(base_messages)
            try:
                for _ in range(5):
                    response = client.chat.completions.create(
                        model=model,
                        messages=messages,
                        tools=TOOL_DEFINITIONS_OPENAI,
                        tool_choice="auto",
                        timeout=35.0,
                    )
                    msg = response.choices[0].message
                    if not msg.tool_calls:
                        final_text = (msg.content or "").strip()
                        if final_text:
                            return final_text, f"{llm_cfg['provider']} · {model}"
                        break

                    assistant_msg: dict[str, Any] = {
                        "role": "assistant",
                        "content": msg.content or "",
                        "tool_calls": [
                            {
                                "id": call.id,
                                "type": "function",
                                "function": {
                                    "name": call.function.name,
                                    "arguments": call.function.arguments or "{}",
                                },
                            }
                            for call in msg.tool_calls
                        ],
                    }
                    messages.append(assistant_msg)
                    for call in msg.tool_calls:
                        name = call.function.name
                        try:
                            args = json.loads(call.function.arguments or "{}")
                        except json.JSONDecodeError:
                            args = {}
                        result = self._dispatch_tool(name, args, allow_network=allow_network)
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call.id,
                                "content": json.dumps(result),
                            }
                        )
            except Exception as exc:
                self.last_tool_trace.append(f"llm_api fallback ({model}: {type(exc).__name__})")
                continue
        return None, None

    def _dispatch_tool(self, name: str, args: dict[str, Any], allow_network: bool = True) -> dict[str, Any]:
        profile = load_business_profile()
        self.last_tool_trace.append(f"{name}({json.dumps(args)})")
        if name == "search_us_grants":
            return search_us_grants(
                query=str(args.get("query", "")),
                state=str(args.get("state") or profile.get("state", "NY")),
                scope=str(args.get("scope") or "all"),
                limit=int(args.get("limit") or 8),
                allow_network=allow_network,
            )
        if name == "score_eligibility":
            return score_eligibility(str(args.get("opportunity", "#1")), profile)
        if name == "manage_tracker":
            return manage_tracker(
                action=str(args.get("action", "list")),
                item={
                    "target": args.get("target"),
                    "status": args.get("status"),
                    "notes": args.get("notes"),
                },
            )
        if name == "generate_brief":
            return generate_brief(str(args.get("opportunity_id", "#1")), allow_network=allow_network)
        if name == "verify_pending_queue":
            return run_verification_pass(allow_network=allow_network)
        if name == "remove_submission":
            return remove_submission(str(args.get("target", "")))
        return {"error": f"Unknown tool: {name}"}

    # ------------------------------------------------------------------
    # Backend 3: Deterministic Local Multi-Step Tool Orchestrator
    # ------------------------------------------------------------------

    def _run_local_orchestrator(self, message: str, allow_network: bool = True) -> str:
        lowered = message.lower()
        profile = load_business_profile()
        sections: list[str] = []

        wants_search = any(
            w in lowered
            for w in ("find", "search", "discover", "look for", "closing soon", "grants", "microloan", "sbir", "sttr", "funding")
        )
        wants_score = any(w in lowered for w in ("score", "eligib", "fit", "evaluate", "rank", "match"))
        wants_add = any(w in lowered for w in ("add ", "save ", "track ")) and not any(
            w in lowered for w in ("remove", "delete", "update", "change", "mark", "set ")
        )
        wants_update = any(w in lowered for w in ("update ", "change ", "mark ", "move ", "set ")) and any(
            w in lowered for w in ("status", "drafting", "submitted", "shortlisted", "researching")
        )
        wants_remove = any(w in lowered for w in ("remove ", "delete ", "drop "))
        wants_submission_remove = wants_remove and any(
            term in lowered for term in ("submission", "queue entry", "queued entry")
        )
        wants_list_tracker = any(
            phrase in lowered for phrase in ("show my tracker", "list tracker", "my tracker", "saved opportunities", "list saved")
        )
        wants_brief = any(w in lowered for w in ("brief", "summarize", "summary", "requirements", "next steps", "documents"))

        # Prevent pure action commands like "Add #1 to my tracker" from accidentally triggering a fresh search
        if (wants_add or wants_update or wants_remove or wants_brief or wants_list_tracker) and not any(
            w in lowered for w in ("find", "search", "discover", "closing soon", "what ", "which ", "verified", "new ")
        ):
            wants_search = False
        # Prevent "Score the top 3 against my profile" from triggering a brand-new search if results exist
        if wants_score and not any(
            w in lowered for w in ("find", "search", "discover", "what ", "which ", "verified", "new ")
        ):
            wants_search = False
        # If user asks "What new NY grants were just verified that fit my business profile?",
        # show the crisp search results cards (which already include fit scores) without duplicating score cards.
        if wants_search and wants_score and "score" not in lowered and "evaluate" not in lowered:
            wants_score = False

        # Step A: Search
        if wants_search:
            state = _extract_state_from_text(message, profile.get("state", "NY")).upper()
            scope = _extract_scope_from_text(message)
            search_out = self._dispatch_tool(
                "search_us_grants",
                {"query": message, "state": state, "scope": scope, "limit": 6},
                allow_network=allow_network,
            )
            opps = search_out.get("opportunities", [])
            sections.append(self._format_search_results(opps, state, scope, search_out.get("note", ""), profile))

        # Step B: Score Eligibility
        if wants_score:
            target = _extract_target_ref(message)
            top_m = re.search(r"top\s*(\d+)", lowered)
            if target and not top_m:
                res = self._dispatch_tool("score_eligibility", {"opportunity": target}, allow_network=allow_network)
                sections.append(self._format_score_cards([res], profile))
            else:
                n = int(top_m.group(1)) if top_m else 3
                candidates = load_last_search_results()
                if not candidates:
                    candidates = self._dispatch_tool(
                        "search_us_grants",
                        {
                            "query": profile.get("industry_keywords", "small business tech"),
                            "state": profile.get("state", "NY"),
                            "scope": "all",
                            "limit": max(n, 5),
                        },
                        allow_network=allow_network,
                    ).get("opportunities", [])
                scored = [
                    self._dispatch_tool("score_eligibility", {"opportunity": f"#{i + 1}"}, allow_network=allow_network)
                    for i in range(min(n, len(candidates)))
                ]
                scored.sort(key=lambda x: x.get("fit_score", 0), reverse=True)
                sections.append(self._format_score_cards(scored, profile))

        # Step C: Add to Tracker
        if wants_add:
            target = _extract_target_ref(message) or self._guess_title_target(message) or "#1"
            status = _extract_status_from_text(message, default="Researching")
            res = self._dispatch_tool(
                "manage_tracker",
                {"action": "add", "target": target, "status": status},
                allow_network=allow_network,
            )
            if res.get("error"):
                sections.append(f"**Tracker Add Failed:** {res['error']}")
            else:
                it = res["item"]
                verb = "Updated existing entry in" if res.get("updated_existing") else "Added to"
                amount_pretty = str(it.get("amount", "TBD")).replace(" - ", " – ")
                deadline_pretty = format_human_date(it.get("deadline"))
                sections.append(
                    f"### Tracker Updated\n\n"
                    f"{verb} your Funding Tracker: **{it['opportunity']}**\n\n"
                    f"- **Status:** {it['status']} · **Fit Score:** {it['fit_score']}/100\n"
                    f"- **Amount:** {amount_pretty}\n"
                    f"- **Deadline:** {deadline_pretty}\n"
                    f"- **Scope:** {it['scope']}\n\n"
                    f"<sub>ID: {it['id']}</sub>"
                )

        # Step D: Update Tracker Status
        if wants_update:
            target = _extract_target_ref(message) or self._guess_title_target(message) or "#1"
            status = _extract_status_from_text(message, default="Shortlisted")
            res = self._dispatch_tool(
                "manage_tracker",
                {"action": "update_status", "target": target, "status": status},
                allow_network=allow_network,
            )
            if res.get("error"):
                sections.append(f"**Tracker Update Failed:** {res['error']}")
            else:
                it = res["item"]
                sections.append(
                    f"### Tracker Status Updated\n\n"
                    f"Updated **{it['opportunity']}** to **{it['status']}**.\n\n"
                    f"<sub>ID: {it['id']}</sub>"
                )

        # Step E: Remove from Tracker
        if wants_remove and wants_submission_remove:
            target = _extract_submission_target(message)
            if not target:
                sections.append(
                    "Please specify the submission ID or exact URL to remove from the queue."
                )
            else:
                res = self._dispatch_tool(
                    "remove_submission",
                    {"target": target},
                    allow_network=allow_network,
                )
                if res.get("error"):
                    sections.append(f"**Submission Removal Failed:** {res['error']}")
                else:
                    removed = res["removed"]
                    sections.append(
                        f"### Submission Removed\n\n"
                        f"Removed **{removed['id']}** ({removed['url']}) from the community queue. "
                        f"Remaining submissions: **{res['queue_count']}**."
                    )

        elif wants_remove:
            target = _extract_target_ref(message) or self._guess_title_target(message)
            if not target:
                sections.append("Please specify which tracker item to remove (e.g., `Remove #1 from my tracker`).")
            else:
                res = self._dispatch_tool(
                    "manage_tracker",
                    {"action": "remove", "target": target},
                    allow_network=allow_network,
                )
                if res.get("error"):
                    sections.append(f"**Tracker Remove Failed:** {res['error']}")
                else:
                    rem = res["removed"]
                    sections.append(
                        f"### Removed from Tracker\n\n"
                        f"Removed **{rem['opportunity']}**. Remaining tracked items: **{res['count']}**.\n\n"
                        f"<sub>ID: {rem['id']}</sub>"
                    )

        # Step F: Generate Brief
        if wants_brief:
            target = _extract_target_ref(message) or self._guess_title_target(message) or "#1"
            res = self._dispatch_tool(
                "generate_brief",
                {"opportunity_id": target},
                allow_network=allow_network,
            )
            if res.get("error"):
                sections.append(f"**Brief Failed:** {res['error']}")
            else:
                sections.append(res["brief_markdown"])

        # Step G: List Tracker
        if wants_list_tracker and not (wants_add or wants_update or wants_remove):
            res = self._dispatch_tool("manage_tracker", {"action": "list"}, allow_network=allow_network)
            items = res.get("items", [])
            if not items:
                sections.append("Your funding tracker is currently empty. Ask me to search for grants and add one!")
            else:
                cards = [f"### Saved Funding Tracker ({len(items)} items)"]
                for idx, it in enumerate(items, start=1):
                    amount_pretty = str(it.get("amount", "TBD")).replace(" - ", " – ")
                    deadline_pretty = format_human_date(it.get("deadline"))
                    cards.append(
                        f"### #{idx}. {it.get('opportunity')}\n"
                        f"**Status:** {it.get('status')} · **Fit Score:** {it.get('fit_score')}/100\n\n"
                        f"- **Amount:** {amount_pretty}\n"
                        f"- **Deadline:** {deadline_pretty}\n"
                        f"- **Scope:** {it.get('scope')}\n\n"
                        f"<sub>ID: {it.get('id')}</sub>"
                    )
                sections.append("\n\n---\n\n".join(cards))

        # Fallback: default to a profile-aware search if intent wasn't matched
        if not sections:
            state = _extract_state_from_text(message, profile.get("state", "NY")).upper()
            scope = _extract_scope_from_text(message)
            search_out = self._dispatch_tool(
                "search_us_grants",
                {
                    "query": message or profile.get("industry_keywords", "small business"),
                    "state": state,
                    "scope": scope,
                    "limit": 5,
                },
                allow_network=allow_network,
            )
            opps = search_out.get("opportunities", [])
            sections.append(self._format_search_results(opps, state, scope, search_out.get("note", ""), profile))

        return "\n\n---\n\n".join(sections)

    @staticmethod
    def _guess_title_target(message: str) -> str | None:
        """Match a known tracker or search opportunity name mentioned inside free text."""
        lowered = message.lower()
        for pool in (load_last_search_results(), load_tracker()):
            for item in pool:
                title = str(item.get("opportunity", ""))
                # Check distinctive tokens (e.g., NSF, NYSERDA, ESD, AFWERX, STEP, Microloan)
                key_words = [
                    w for w in re.findall(r"[a-zA-Z0-9]+", title.lower())
                    if len(w) >= 3 and w not in {"the", "and", "for", "small", "business", "grant", "sample", "program", "state", "fund", "phase"}
                ]
                if any(re.search(rf"\b{re.escape(w)}\b", lowered) for w in key_words[:4]):
                    return str(item.get("id"))
        return None

    @staticmethod
    def _format_search_results(
        opps: list[dict[str, Any]],
        state: str,
        scope: str,
        note: str,
        profile: dict[str, Any],
    ) -> str:
        scope_label = "Federal & State" if scope == "all" else scope.title()
        header = f"## US Funding Opportunities — {state.upper()} ({scope_label})\n*{note}*"
        if not opps:
            return (
                f"{header}\n\n"
                "No matching opportunities found. Try broadening your keywords or searching across all scopes."
            )

        blocks: list[str] = [header]
        for opp in opps:
            sc = score_eligibility(opp, profile)
            amount_pretty = str(opp.get("amount", "TBD")).replace(" - ", " – ")
            deadline_pretty = format_human_date(opp.get("deadline"))
            url = str(opp.get("url") or "").strip()
            portal_part = f" · [Official Portal]({url})" if url else ""
            blocks.append(
                f"### #{opp['rank']}. {opp['opportunity']}\n"
                f"**Fit Score:** {sc.get('fit_score', 0)}/100 ({sc.get('grade', '')}){portal_part}\n\n"
                f"- **Amount:** {amount_pretty}\n"
                f"- **Deadline:** {deadline_pretty}\n"
                f"- **Type:** {opp.get('funding_type', 'Grant')} · {opp['scope']}\n\n"
                f"<sub>ID: {opp['id']}</sub>"
            )

        blocks.append(
            "**Next steps:** Ask me to *\"Score the top 3 against my profile\"*, "
            "*\"Add #1 to my tracker as Drafting\"*, or *\"Generate a brief for #1\"*."
        )
        return "\n\n---\n\n".join(blocks)

    @staticmethod
    def _format_score_cards(scores: list[dict[str, Any]], profile: dict[str, Any]) -> str:
        country = str(profile.get("country", "US")).upper()
        state = str(profile.get("state", "NY")).upper()
        header = (
            f"## Eligibility Fit Evaluation\n"
            f"*Profile: {country}-{state} · {profile.get('entity_type', 'LLC')} · {profile.get('stage', 'Early')}*"
        )
        blocks: list[str] = [header]
        for idx, s in enumerate(scores, start=1):
            if s.get("error"):
                blocks.append(f"- {s['error']}")
                continue
            b = s.get("breakdown", {})
            amount_pretty = str(s.get("amount", "TBD")).replace(" - ", " – ")
            deadline_pretty = format_human_date(s.get("deadline"))
            card_lines = [
                f"### #{idx}. {s['opportunity']}",
                f"**Fit Score:** {s['fit_score']}/100 ({s['grade']})",
                "",
                f"- **Amount:** {amount_pretty} · **Deadline:** {deadline_pretty} · **Scope:** {s.get('scope')}",
                f"- **Score Breakdown:** Geography {b.get('geography', 0)}/25 · Entity {b.get('entity_type', 0)}/25 · "
                f"Stage {b.get('stage', 0)}/25 · Industry {b.get('industry', 0)}/25",
            ]
            if s.get("matched_criteria"):
                card_lines.append("- **Matched:** " + "; ".join(s["matched_criteria"]))
            if s.get("potential_disqualifiers"):
                card_lines.append("- **Risks / Disqualifiers:** " + "; ".join(s["potential_disqualifiers"]))
            card_lines.append(f"- **Recommendation:** {s.get('recommendation', '')}")
            card_lines.append("")
            card_lines.append(f"<sub>ID: {s['opportunity_id']}</sub>")
            blocks.append("\n".join(card_lines))
        return "\n\n---\n\n".join(blocks)
