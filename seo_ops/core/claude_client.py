"""
Thin wrapper around the Anthropic Messages API used to turn raw task
output (lists of URLs, metrics, diffs) into a short human-readable
explanation -- e.g. "why did rankings drop" or "what pattern do these
40 unindexed pages share".

Kept deliberately small: one function, one responsibility.
"""

import json
import os
from typing import Any, Dict

import requests

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"

SYSTEM_PROMPT = (
    "You are an SEO analyst. You will be given structured JSON output from "
    "an automated SEO check. Write a concise, specific summary (max 150 words) "
    "for a technical SEO lead: what happened, the most likely root cause, and "
    "one concrete next action. No preamble, no restating the raw data verbatim."
)


def summarize_task_result(
    task_result: Dict[str, Any],
    api_key: str = None,
    model: str = "claude-sonnet-4-6",
    timeout: int = 30,
) -> str:
    """
    Sends a task result dict to Claude and returns a short text summary.
    Falls back to the task's own `summary` field if the API call fails,
    so a broken/missing key never breaks the pipeline.
    """
    api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return task_result.get("summary", "No summary available (no API key configured).")

    payload = {
        "model": model,
        "max_tokens": 300,
        "system": SYSTEM_PROMPT,
        "messages": [
            {
                "role": "user",
                "content": json.dumps(task_result, default=str)[:20000],
            }
        ],
    }
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    try:
        resp = requests.post(
            ANTHROPIC_API_URL, headers=headers, json=payload, timeout=timeout
        )
        resp.raise_for_status()
        data = resp.json()
        text_blocks = [b["text"] for b in data.get("content", []) if b.get("type") == "text"]
        return "\n".join(text_blocks).strip() or task_result.get("summary", "")
    except requests.RequestException as exc:
        return f"[Claude summarization failed: {exc}] {task_result.get('summary', '')}"
