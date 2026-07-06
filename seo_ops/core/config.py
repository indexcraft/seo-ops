"""
Config loader for SEO-Ops.

Reads a YAML config file that defines:
  - global settings (timezone, output paths, notifier config)
  - a list of jobs, each mapping a schedule to a task + params

Environment variables referenced as ${VAR_NAME} inside the YAML are
resolved at load time so secrets never need to live in the file itself.
"""

import os
import re
import yaml
from dataclasses import dataclass, field
from typing import Any, Dict, List

_ENV_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)\}")


def _resolve_env(value: Any) -> Any:
    if isinstance(value, str):
        def _sub(match):
            var_name = match.group(1)
            return os.environ.get(var_name, "")
        return _ENV_PATTERN.sub(_sub, value)
    if isinstance(value, dict):
        return {k: _resolve_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_env(v) for v in value]
    return value


@dataclass
class JobConfig:
    name: str
    task: str
    schedule: str  # cron expression, e.g. "0 9 * * MON"
    params: Dict[str, Any] = field(default_factory=dict)
    notify: List[str] = field(default_factory=list)  # e.g. ["slack", "file"]
    summarize_with_claude: bool = False
    enabled: bool = True


@dataclass
class AppConfig:
    timezone: str
    output_dir: str
    slack_webhook_url: str
    smtp: Dict[str, Any]
    claude_api_key: str
    claude_model: str
    jobs: List[JobConfig]


def load_config(path: str) -> AppConfig:
    with open(path, "r") as f:
        raw = yaml.safe_load(f)

    raw = _resolve_env(raw)

    global_cfg = raw.get("global", {})
    jobs_raw = raw.get("jobs", [])

    jobs = [
        JobConfig(
            name=j["name"],
            task=j["task"],
            schedule=j["schedule"],
            params=j.get("params", {}),
            notify=j.get("notify", ["file"]),
            summarize_with_claude=j.get("summarize_with_claude", False),
            enabled=j.get("enabled", True),
        )
        for j in jobs_raw
    ]

    return AppConfig(
        timezone=global_cfg.get("timezone", "Asia/Kolkata"),
        output_dir=global_cfg.get("output_dir", "./reports"),
        slack_webhook_url=global_cfg.get("slack_webhook_url", ""),
        smtp=global_cfg.get("smtp", {}),
        claude_api_key=global_cfg.get("claude_api_key", ""),
        claude_model=global_cfg.get("claude_model", "claude-sonnet-4-6"),
        jobs=jobs,
    )
