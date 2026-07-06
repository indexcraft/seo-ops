"""
Command-line interface for SEO-Ops.

Usage:
    python -m seo_ops.cli run --job weekly_indexation_check --config config.yaml
    python -m seo_ops.cli run-all --config config.yaml
    python -m seo_ops.cli schedule --config config.yaml
    python -m seo_ops.cli list-tasks
    python -m seo_ops.cli serve --config config.yaml --port 8080
"""

import argparse
import json
import logging
import sys

from seo_ops.core.config import load_config
from seo_ops.core.scheduler import run_once, run_all_once, start_scheduler
import seo_ops.tasks  # noqa: F401  (registers all built-in tasks)
from seo_ops.core.task_base import TASK_REGISTRY

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def main():
    parser = argparse.ArgumentParser(prog="seo-ops", description="Recurring SEO automation runner")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run a single job once")
    p_run.add_argument("--job", required=True, help="Job name as defined in config.yaml")
    p_run.add_argument("--config", required=True)

    p_run_all = sub.add_parser("run-all", help="Run every enabled job once, in sequence")
    p_run_all.add_argument("--config", required=True)

    p_schedule = sub.add_parser("schedule", help="Start the long-running cron scheduler")
    p_schedule.add_argument("--config", required=True)

    sub.add_parser("list-tasks", help="List all registered task types")

    p_serve = sub.add_parser("serve", help="Start a webhook server so n8n (or anything) can trigger jobs on demand")
    p_serve.add_argument("--config", required=True)
    p_serve.add_argument("--port", type=int, default=8080)

    args = parser.parse_args()

    if args.command == "list-tasks":
        print(json.dumps(sorted(TASK_REGISTRY.keys()), indent=2))
        return

    if args.command == "run":
        config = load_config(args.config)
        result = run_once(args.job, config)
        print(json.dumps(result, indent=2, default=str))
        sys.exit(0 if result["result"]["ok"] else 1)

    if args.command == "run-all":
        config = load_config(args.config)
        results = run_all_once(config)
        print(json.dumps(results, indent=2, default=str))
        sys.exit(0 if all(r["result"]["ok"] for r in results) else 1)

    if args.command == "schedule":
        config = load_config(args.config)
        start_scheduler(config)
        return

    if args.command == "serve":
        from seo_ops.api.webhook_server import run_server
        config = load_config(args.config)
        run_server(config, port=args.port)
        return


if __name__ == "__main__":
    main()
