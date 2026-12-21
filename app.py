"""US Small Business Funding Researcher & Tracker — Gradio Frontend powered by OpenClaw."""

from __future__ import annotations

import os
import re
from typing import Any

import gradio as gr

from agent.config import (
    COUNTRY_CONFIG,
    DEFAULT_COUNTRY,
    DEFAULT_STATE,
    ENTITY_TYPES,
    STAGES,
    US_STATES,
)
from agent.openclaw_agent import FundingResearcherAgent
from agent.tools import (
    export_tracker_csv,
    format_compact_amount,
    format_human_date,
    load_business_profile,
    load_pending_queue,
    load_tracker,
    load_verified_catalog,
    save_business_profile,
    submit_opportunity,
)

TRACKER_HEADERS = ["Opportunity", "Scope", "Amount", "Deadline", "Fit Score", "Status"]
QUEUE_HEADERS = ["URL", "Scope", "State", "Status", "Verification Note"]

AGENT = FundingResearcherAgent()

# ---------------------------------------------------------------------------
# Sharp, high-contrast editorial theme (neutral slate + restrained warm ochre)
# ---------------------------------------------------------------------------

EDITORIAL_THEME = gr.themes.Base(
    primary_hue=gr.themes.colors.amber,
    secondary_hue=gr.themes.colors.stone,
    neutral_hue=gr.themes.colors.stone,
    font=[gr.themes.GoogleFont("Inter"), "system-ui", "sans-serif"],
    font_mono=[gr.themes.GoogleFont("JetBrains Mono"), "ui-monospace", "monospace"],
).set(
    body_background_fill="#fafaf9",
    block_background_fill="#ffffff",
    block_border_color="#d6d3d1",
    block_border_width="1px",
    block_radius="2px",
    block_shadow="none",
    block_label_background_fill="#f5f5f4",
    block_label_border_color="#d6d3d1",
    block_label_text_color="#292524",
    block_label_radius="0px",
    block_title_text_color="#1c1917",
    input_background_fill="#ffffff",
    input_border_color="#d6d3d1",
    input_border_color_focus="#b45309",
    input_radius="2px",
    button_primary_background_fill="#1c1917",
    button_primary_background_fill_hover="#b45309",
    button_primary_border_color="#1c1917",
    button_primary_text_color="#ffffff",
    button_secondary_background_fill="#ffffff",
    button_secondary_background_fill_hover="#f5f5f4",
    button_secondary_border_color="#a8a29e",
    button_secondary_text_color="#1c1917",
    button_large_radius="2px",
    button_small_radius="2px",
    border_color_primary="#d6d3d1",
    table_border_color="#e7e5e4",
    table_even_background_fill="#fafaf9",
    table_odd_background_fill="#ffffff",
)

CUSTOM_CSS = """
.gradio-container {
    max-width: 1220px !important;
    margin: 0 auto !important;
}

/* Restrained editorial typography & tabs */
.tab-nav button {
    border-radius: 0 !important;
    font-weight: 600 !important;
    color: #57534e !important;
}
.tab-nav button.selected {
    color: #1c1917 !important;
    border-bottom: 2px solid #b45309 !important;
}

/* Remove bright Gradio chip backgrounds on labels */
label span, .block > label {
    background: transparent !important;
    color: #44403c !important;
    font-weight: 600 !important;
    letter-spacing: 0.01em;
}

/* Distinct, easy-to-scan user vs. assistant chat bubbles (single clean border) */
#funding-chatbot [data-testid="user"] {
    background-color: #f6efe2 !important;
    border: 1px solid #e2cfa9 !important;
    border-left: 3px solid #b45309 !important;
    border-radius: 2px !important;
    color: #1c1917 !important;
    padding: 10px 14px !important;
}

#funding-chatbot [data-testid="bot"] {
    background-color: #ffffff !important;
    border: 1px solid #e7e5e4 !important;
    border-radius: 2px !important;
    color: #1c1917 !important;
    padding: 14px 18px !important;
}

#funding-chatbot .message.user,
#funding-chatbot .message.bot {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
}

#funding-chatbot h2 {
    font-size: 1.08rem !important;
    margin: 0 0 4px 0 !important;
    color: #1c1917 !important;
}
#funding-chatbot h3 {
    font-size: 0.98rem !important;
    margin: 6px 0 4px 0 !important;
    color: #1c1917 !important;
}
#funding-chatbot hr {
    border: 0 !important;
    border-top: 1px solid #e7e5e4 !important;
    margin: 14px 0 !important;
}
#funding-chatbot a {
    color: #b45309 !important;
    text-decoration: underline;
    font-weight: 500;
}
#funding-chatbot sub {
    color: #78716c !important;
    font-size: 0.78rem !important;
}

/* Clean full-width tables with no cramped cells or mid-word splits */
#tracker-table table, #queue-table table {
    width: 100% !important;
    table-layout: fixed !important;
}
#tracker-table th, #queue-table th {
    background-color: #f5f5f4 !important;
    color: #1c1917 !important;
    font-weight: 600 !important;
    white-space: nowrap !important;
}
#tracker-table td {
    white-space: normal !important;
    word-break: normal !important;
    overflow-wrap: break-word !important;
    vertical-align: top !important;
}
#tracker-table td:nth-child(n+2) {
    white-space: nowrap !important;
}
#queue-table td {
    white-space: normal !important;
    word-break: break-word !important;
    vertical-align: top !important;
}
#queue-table td:nth-child(2),
#queue-table td:nth-child(3),
#queue-table td:nth-child(4) {
    white-space: nowrap !important;
    word-break: normal !important;
}

/* Consistent single-line button sizing across both tabs */
button.primary, button.secondary {
    white-space: nowrap !important;
    min-height: 42px !important;
    padding: 8px 22px !important;
}

/* Subtle muted status bar */
.meta-banner p {
    color: #57534e !important;
    font-size: 0.88rem !important;
    margin: 2px 0 8px 0 !important;
}
"""


# ---------------------------------------------------------------------------
# Tab 1 helpers: Personal Research & Tracker
# ---------------------------------------------------------------------------

def _clean_display_title(title: str) -> str:
    return re.sub(r"^\s*\[Sample\]\s*", "", str(title or ""), flags=re.I).strip()


def format_tracker_rows() -> list[list[Any]]:
    """Load data/funding_tracker.json and return compact, readable rows for gr.Dataframe."""
    items = load_tracker()
    rows: list[list[Any]] = []
    for item in items:
        rows.append(
            [
                _clean_display_title(item.get("opportunity", "")),
                str(item.get("scope", "")),
                format_compact_amount(item.get("amount", "")),
                format_human_date(item.get("deadline", ""), short=True),
                int(item.get("fit_score", 0) or 0),
                str(item.get("status", "Researching")),
            ]
        )
    return rows


def format_tracker_summary() -> str:
    """Return a concise status line for the tracker panel."""
    items = load_tracker()
    if not items:
        return "**0 tracked opportunities** — ask OpenClaw to search and add grants."
    counts: dict[str, int] = {}
    for item in items:
        st = str(item.get("status", "Researching"))
        counts[st] = counts.get(st, 0) + 1
    breakdown = " · ".join(f"{k}: {v}" for k, v in counts.items())
    return f"**{len(items)} tracked** ({breakdown})"


def format_backend_banner() -> str:
    status = AGENT.get_backend_status()
    oc_tag = "CLI detected" if status["openclaw_cli_installed"] else "CLI not found"
    gw_tag = "Gateway online" if status["openclaw_gateway_running"] else "Gateway offline"
    verified_count = len(load_verified_catalog())
    return (
        f"**Runtime:** {status['active_backend']} · **OpenClaw:** {oc_tag} ({gw_tag}) · "
        f"**Verified Catalog:** {verified_count} · **Policy:** security/openshell_policy.yaml"
    )


def handle_save_profile(
    country: str,
    state: str,
    entity_type: str,
    industry_keywords: str,
    stage: str,
) -> tuple[str, str]:
    clean_country = str(country or DEFAULT_COUNTRY).strip().upper()
    clean_state = str(state or DEFAULT_STATE).strip().upper()
    updated = save_business_profile(
        {
            "country": clean_country,
            "state": clean_state,
            "entity_type": entity_type,
            "industry_keywords": industry_keywords.strip(),
            "stage": stage,
        }
    )
    return (
        updated["state"],
        f"Saved profile ({updated['country']}-{updated['state']} · {updated['entity_type']} · {updated['stage']}).",
    )


def handle_chat_turn(
    user_message: str,
    history: list[dict[str, str]] | None,
) -> tuple[str, list[dict[str, str]], list[list[Any]], str, str, str]:
    """Run one OpenClaw researcher turn and auto-refresh the tracker table."""
    chat = list(history or [])
    cleaned = (user_message or "").strip()
    if not cleaned:
        return (
            "",
            chat,
            format_tracker_rows(),
            format_tracker_summary(),
            export_tracker_csv(),
            format_backend_banner(),
        )

    result = AGENT.run_turn(cleaned, chat_history=chat)
    reply = result.get("reply", "")
    trace = result.get("tool_trace") or []
    clean_trace = [t.split("(")[0].strip() for t in trace if not t.startswith("llm_api fallback")]
    if clean_trace:
        reply = f"{reply}\n\n<sub>Tools used: {' → '.join(clean_trace)} · Runtime: {result.get('backend')}</sub>"

    chat.append({"role": "user", "content": cleaned})
    chat.append({"role": "assistant", "content": reply})

    return (
        "",
        chat,
        format_tracker_rows(),
        format_tracker_summary(),
        export_tracker_csv(),
        format_backend_banner(),
    )


def handle_refresh_tracker() -> tuple[list[list[Any]], str, str]:
    return format_tracker_rows(), format_tracker_summary(), export_tracker_csv()


# ---------------------------------------------------------------------------
# Tab 2 helpers: Community Submission Queue & Verification Pass
# ---------------------------------------------------------------------------

def format_queue_rows() -> list[list[Any]]:
    """Load data/pending_queue.json and return table rows for Queue Status gr.Dataframe."""
    entries = load_pending_queue()
    rows: list[list[Any]] = []
    for entry in entries:
        state_val = str(entry.get("state", "ALL")).strip().upper()
        rows.append(
            [
                str(entry.get("url", "")),
                str(entry.get("scope", "Federal")),
                "—" if state_val in {"ALL", ""} else state_val,
                str(entry.get("status", "pending")),
                str(entry.get("verification_reason") or entry.get("note") or ""),
            ]
        )
    return rows


def format_queue_summary() -> str:
    entries = load_pending_queue()
    verified_total = len(load_verified_catalog())
    counts = {"pending": 0, "verified": 0, "flagged": 0, "rejected": 0}
    for entry in entries:
        st = str(entry.get("status", "pending")).lower()
        if st in counts:
            counts[st] += 1
    return (
        f"**Queue:** {len(entries)} total "
        f"(pending: {counts['pending']} · verified: {counts['verified']} · "
        f"flagged: {counts['flagged']} · rejected: {counts['rejected']}) · "
        f"**Shared Verified Catalog:** {verified_total}"
    )


def handle_submit_opportunity(
    url: str,
    scope: str,
    state: str,
    note: str,
) -> tuple[str, str, list[list[Any]], str, str]:
    res = submit_opportunity(url=url, scope=scope, state=(state or "").upper(), note=note)
    if res.get("error"):
        return (
            url,
            note,
            format_queue_rows(),
            format_queue_summary(),
            f"**Submission error:** {res['error']}",
        )
    entry = res["submitted"]
    return (
        "",
        "",
        format_queue_rows(),
        format_queue_summary(),
        f"Queued {entry['id']} ({entry['url']}) as **pending**. "
        f"Click **Run Verification Pass** to let OpenClaw verify and gate it.",
    )


def handle_refresh_queue() -> tuple[list[list[Any]], str, str]:
    return format_queue_rows(), format_queue_summary(), format_backend_banner()


def handle_run_verification_pass() -> tuple[list[list[Any]], str, str, str]:
    outcome = AGENT.run_queue_verification()
    return (
        format_queue_rows(),
        format_queue_summary(),
        outcome.get("summary", "Verification pass finished."),
        format_backend_banner(),
    )


def _toggle_state_dropdown(scope: str) -> dict[str, Any]:
    is_state = str(scope or "").strip().lower() == "state"
    return gr.update(interactive=is_state, value=DEFAULT_STATE if is_state else None)


# ---------------------------------------------------------------------------
# Gradio Blocks Application
# ---------------------------------------------------------------------------

def build_app() -> gr.Blocks:
    profile = load_business_profile()
    profile_country = str(profile.get("country", DEFAULT_COUNTRY)).strip().upper()
    profile_state = str(profile.get("state", DEFAULT_STATE)).strip().upper()
    if profile_state not in US_STATES:
        profile_state = DEFAULT_STATE
    initial_csv = export_tracker_csv()

    with gr.Blocks(title="US Small Business Funding Researcher & Tracker") as demo:
        gr.Markdown(
            "# US Small Business Funding Researcher & Tracker\n"
            "Discover, score, brief, and track **US Federal & State** grants, SBIR/STTR, "
            "innovation funds, and microloans with **OpenClaw**."
        )
        backend_status = gr.Markdown(format_backend_banner(), elem_classes=["meta-banner"])

        with gr.Tabs():
            # ===============================================================
            # TAB 1: Research & Track (Personal Workspace)
            # ===============================================================
            with gr.Tab("Research & Track"):
                with gr.Accordion("Business Profile & Settings", open=False):
                    with gr.Row():
                        country_dd = gr.Dropdown(
                            label="Country",
                            choices=list(COUNTRY_CONFIG.keys()),
                            value=profile_country,
                            interactive=True,
                        )
                        state_dd = gr.Dropdown(
                            label="State",
                            choices=US_STATES,
                            value=profile_state,
                            interactive=True,
                        )
                        entity_dd = gr.Dropdown(
                            label="Entity Type",
                            choices=ENTITY_TYPES,
                            value=profile.get("entity_type", "LLC"),
                            interactive=True,
                        )
                        stage_dd = gr.Dropdown(
                            label="Stage",
                            choices=STAGES,
                            value=profile.get("stage", "Early"),
                            interactive=True,
                        )
                    keywords_tb = gr.Textbox(
                        label="Industry / Keywords",
                        value=profile.get("industry_keywords", ""),
                        placeholder="e.g., AI, software, clean tech, developer tools, small business SaaS",
                    )
                    with gr.Row():
                        save_btn = gr.Button("Save Profile", variant="primary", scale=0, min_width=180)
                        save_status = gr.Markdown("")

                # OpenClaw Researcher Chat (full width for airy, scannable cards)
                chatbot = gr.Chatbot(
                    elem_id="funding-chatbot",
                    label="OpenClaw Funding Researcher",
                    height=440,
                    placeholder=(
                        "**Ask OpenClaw to research US funding opportunities.**\n\n"
                        "Searches Grants.gov, curated US/State catalogs, and community-verified "
                        "opportunities in data/verified_catalog.json."
                    ),
                )
                with gr.Row():
                    msg_box = gr.Textbox(
                        placeholder="Ask about federal/state grants, score fit, brief #1, or update your tracker...",
                        show_label=False,
                        scale=6,
                        container=False,
                    )
                    send_btn = gr.Button("Send", variant="primary", scale=1)
                    clear_btn = gr.Button("Clear", variant="secondary", scale=1)

                gr.Examples(
                    label="Quick Prompts",
                    examples=[
                        ["Find federal or NY tech grants closing soon"],
                        ["Score the top 3 against my profile"],
                        ["Add #1 to my tracker as Drafting"],
                        ["Generate a brief for #1"],
                    ],
                    inputs=msg_box,
                )

                # Full-width Funding Tracker below Chat (zero horizontal scrolling)
                gr.Markdown("### Funding Tracker")
                with gr.Row():
                    tracker_summary = gr.Markdown(format_tracker_summary())
                    refresh_btn = gr.Button("Refresh", variant="secondary", scale=0, min_width=140)
                    export_btn = gr.DownloadButton(
                        label="Export CSV",
                        value=initial_csv,
                        variant="secondary",
                        scale=0,
                        min_width=150,
                    )

                tracker_df = gr.Dataframe(
                    elem_id="tracker-table",
                    value=format_tracker_rows(),
                    headers=TRACKER_HEADERS,
                    datatype=["str", "str", "str", "str", "number", "str"],
                    column_widths=["33%", "12%", "14%", "14%", "10%", "17%"],
                    type="array",
                    interactive=False,
                    wrap=True,
                    max_height=340,
                )

            # ===============================================================
            # TAB 2: Suggest an Opportunity (Community Queue & Verification)
            # ===============================================================
            with gr.Tab("Suggest an Opportunity"):
                gr.Markdown(
                    "### Community Submission Queue & OpenClaw Verification\n"
                    "Suggest a US federal or state funding URL without altering anyone's personal tracker. "
                    "Submitted entries land in `data/pending_queue.json` and are vetted by OpenClaw "
                    "(domain safety → fetch/extract → deduplicate & gate) before promotion to `data/verified_catalog.json`."
                )

                with gr.Row():
                    sub_url = gr.Textbox(
                        label="Grant / Funding URL (Required)",
                        placeholder="https://www.mbda.gov/grants/capital-readiness-program",
                        scale=3,
                    )
                    sub_scope = gr.Dropdown(
                        label="Scope",
                        choices=["Federal", "State"],
                        value="Federal",
                        scale=1,
                    )
                    sub_state = gr.Dropdown(
                        label="State (optional if Federal)",
                        choices=US_STATES,
                        value=None,
                        interactive=False,
                        scale=1,
                    )

                sub_note = gr.Textbox(
                    label="Quick Note (Optional)",
                    placeholder="Short summary of eligibility, amount, or deadline...",
                )

                with gr.Row():
                    submit_btn = gr.Button(
                        "Submit for Verification",
                        variant="primary",
                        scale=0,
                        min_width=240,
                    )
                submit_feedback = gr.Markdown("")

                gr.Markdown("### Queue Status")
                queue_summary = gr.Markdown(format_queue_summary())
                queue_df = gr.Dataframe(
                    elem_id="queue-table",
                    value=format_queue_rows(),
                    headers=QUEUE_HEADERS,
                    datatype=["str", "str", "str", "str", "str"],
                    column_widths=["32%", "12%", "10%", "12%", "34%"],
                    type="array",
                    interactive=False,
                    wrap=True,
                    max_height=340,
                )

                with gr.Row():
                    queue_refresh_btn = gr.Button(
                        "Refresh",
                        variant="secondary",
                        scale=0,
                        min_width=160,
                    )
                    verify_pass_btn = gr.Button(
                        "Run Verification Pass",
                        variant="primary",
                        scale=0,
                        min_width=240,
                    )
                verify_feedback = gr.Markdown("")

        # -------------------------------------------------------------------
        # Event wiring: Tab 1
        # -------------------------------------------------------------------
        save_btn.click(
            fn=handle_save_profile,
            inputs=[country_dd, state_dd, entity_dd, keywords_tb, stage_dd],
            outputs=[state_dd, save_status],
        )

        chat_inputs = [msg_box, chatbot]
        chat_outputs = [msg_box, chatbot, tracker_df, tracker_summary, export_btn, backend_status]

        msg_box.submit(fn=handle_chat_turn, inputs=chat_inputs, outputs=chat_outputs)
        send_btn.click(fn=handle_chat_turn, inputs=chat_inputs, outputs=chat_outputs)
        clear_btn.click(fn=lambda: ([], ""), outputs=[chatbot, msg_box])

        refresh_btn.click(
            fn=handle_refresh_tracker,
            outputs=[tracker_df, tracker_summary, export_btn],
        )

        # -------------------------------------------------------------------
        # Event wiring: Tab 2
        # -------------------------------------------------------------------
        sub_scope.change(
            fn=_toggle_state_dropdown,
            inputs=[sub_scope],
            outputs=[sub_state],
        )

        submit_btn.click(
            fn=handle_submit_opportunity,
            inputs=[sub_url, sub_scope, sub_state, sub_note],
            outputs=[sub_url, sub_note, queue_df, queue_summary, submit_feedback],
        )

        queue_refresh_btn.click(
            fn=handle_refresh_queue,
            outputs=[queue_df, queue_summary, backend_status],
        )

        verify_pass_btn.click(
            fn=handle_run_verification_pass,
            outputs=[queue_df, queue_summary, verify_feedback, backend_status],
        )

    return demo


def main() -> None:
    on_hf_space = bool(os.getenv("SPACE_ID"))
    default_host = "0.0.0.0" if on_hf_space else "127.0.0.1"
    host = os.getenv("GRADIO_SERVER_NAME", default_host)
    port = int(os.getenv("GRADIO_SERVER_PORT", "7860"))
    share = os.getenv("GRADIO_SHARE", "false").strip().lower() in {"1", "true", "yes"}
    demo = build_app()
    demo.launch(
        server_name=host,
        server_port=port,
        theme=EDITORIAL_THEME,
        css=CUSTOM_CSS,
        share=share,
        inbrowser=False,
    )


if __name__ == "__main__":
    main()
