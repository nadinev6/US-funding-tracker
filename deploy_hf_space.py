"""One-command deployment script to push this Gradio app to Hugging Face Spaces."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Deploy US Funding Tracker to Hugging Face Spaces.")
    parser.add_argument(
        "--repo",
        default=os.getenv("HF_SPACE_REPO", ""),
        help="Target Space repo id, e.g. 'nadinev6/us-funding-tracker'. Defaults to '<hf-user>/us-funding-tracker'.",
    )
    parser.add_argument("--private", action="store_true", help="Create a private Space instead of public.")
    args = parser.parse_args()

    token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_HUB_TOKEN")
    api = HfApi(token=token)
    try:
        user_info = api.whoami()
    except Exception as exc:
        print(
            "Hugging Face authentication required.\n"
            "Set HF_TOKEN=<your_write_token> (from https://huggingface.co/settings/tokens) "
            "and re-run: python deploy_hf_space.py",
            file=sys.stderr,
        )
        print(f"Details: {exc}", file=sys.stderr)
        return 1

    username = user_info["name"]
    repo_id = args.repo or f"{username}/us-funding-tracker"
    print(f"Creating/updating Hugging Face Space: https://huggingface.co/spaces/{repo_id}")

    api.create_repo(
        repo_id=repo_id,
        repo_type="space",
        space_sdk="gradio",
        private=args.private,
        exist_ok=True,
    )

    api.upload_folder(
        folder_path=str(ROOT),
        repo_id=repo_id,
        repo_type="space",
        commit_message="Deploy US Small Business Funding Researcher & Tracker (OpenClaw + Gradio)",
        ignore_patterns=[
            ".git",
            ".git/**",
            "__pycache__",
            "**/__pycache__/**",
            "*.pyc",
            ".venv/**",
            ".pytest_cache/**",
            ".env",
            "data/.last_search_results.json",
            "data/funding_tracker_export.csv",
        ],
    )
    print(f"Live Space deployed! View build & app at: https://huggingface.co/spaces/{repo_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
