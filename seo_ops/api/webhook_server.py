"""
Minimal Flask server exposing SEO-Ops jobs over HTTP so n8n (or any
external scheduler/CMS webhook) can trigger a run on demand, instead
of relying solely on this tool's own cron scheduler.

Endpoints:
  GET  /health
  GET  /jobs                 -> list configured job names
  POST /jobs/<job_name>/run  -> run that job once, returns result JSON

Example n8n usage: HTTP Request node, POST to
  http://your-host:8080/jobs/weekly_indexation_check/run
triggered by a Webhook node, Cron node, or CMS "on publish" hook.
"""

import logging
from flask import Flask, jsonify

from seo_ops.core.config import AppConfig
from seo_ops.core.scheduler import run_once

logger = logging.getLogger("seo_ops.webhook_server")


def create_app(config: AppConfig) -> Flask:
    app = Flask(__name__)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.get("/jobs")
    def list_jobs():
        return jsonify([{"name": j.name, "task": j.task, "enabled": j.enabled} for j in config.jobs])

    @app.post("/jobs/<job_name>/run")
    def trigger_job(job_name):
        try:
            result = run_once(job_name, config)
            return jsonify(result), 200
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404
        except Exception as exc:  # keep the endpoint alive even if a task blows up
            logger.exception("Job '%s' failed", job_name)
            return jsonify({"error": str(exc)}), 500

    return app


def run_server(config: AppConfig, port: int = 8080):
    app = create_app(config)
    app.run(host="0.0.0.0", port=port)
