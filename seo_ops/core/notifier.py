"""
Output layer. Every job can fan out its result to one or more channels:
  - "file"  -> writes a timestamped JSON + Markdown report to output_dir
  - "slack" -> posts a formatted message to a Slack incoming webhook
  - "email" -> sends via SMTP (plain text)

Each notifier takes (job_name, task_result_dict, summary_text, config)
so it's trivial to add a new channel (e.g. Notion, Airtable) later.
"""

import json
import os
import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from typing import Any, Dict

import requests


def _timestamp_slug() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def notify_file(job_name: str, result: Dict[str, Any], summary: str, config) -> str:
    os.makedirs(config.output_dir, exist_ok=True)
    slug = f"{job_name}_{_timestamp_slug()}"
    json_path = os.path.join(config.output_dir, f"{slug}.json")
    md_path = os.path.join(config.output_dir, f"{slug}.md")

    with open(json_path, "w") as f:
        json.dump(result, f, indent=2, default=str)

    md_lines = [
        f"# {job_name}",
        f"_Generated: {result.get('generated_at', '')}_",
        "",
        "## Summary",
        summary,
        "",
        "## Details",
    ]
    for row in result.get("details", []):
        md_lines.append(f"- {row}")

    with open(md_path, "w") as f:
        f.write("\n".join(md_lines))

    return md_path


def notify_slack(job_name: str, result: Dict[str, Any], summary: str, config) -> bool:
    if not config.slack_webhook_url:
        return False
    status = "✅" if result.get("ok") else "⚠️"
    text = f"*{status} {job_name}*\n{summary}"
    resp = requests.post(config.slack_webhook_url, json={"text": text}, timeout=15)
    return resp.status_code == 200


def notify_email(job_name: str, result: Dict[str, Any], summary: str, config) -> bool:
    smtp_cfg = config.smtp
    if not smtp_cfg or not smtp_cfg.get("to"):
        return False

    msg = MIMEText(summary)
    msg["Subject"] = f"[SEO-Ops] {job_name}"
    msg["From"] = smtp_cfg.get("from", "seo-ops@localhost")
    msg["To"] = smtp_cfg["to"]

    with smtplib.SMTP(smtp_cfg.get("host", "localhost"), smtp_cfg.get("port", 587)) as server:
        if smtp_cfg.get("use_tls", True):
            server.starttls()
        if smtp_cfg.get("username"):
            server.login(smtp_cfg["username"], smtp_cfg["password"])
        server.sendmail(msg["From"], [msg["To"]], msg.as_string())
    return True


NOTIFIERS = {
    "file": notify_file,
    "slack": notify_slack,
    "email": notify_email,
}


def dispatch(channels, job_name: str, result: Dict[str, Any], summary: str, config):
    outcomes = {}
    for channel in channels:
        fn = NOTIFIERS.get(channel)
        if not fn:
            outcomes[channel] = "unknown channel"
            continue
        try:
            outcomes[channel] = fn(job_name, result, summary, config)
        except Exception as exc:  # notifier failures should never crash the job
            outcomes[channel] = f"failed: {exc}"
    return outcomes
