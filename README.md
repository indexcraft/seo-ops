# SEO-Ops: Recurring SEO Automation Runner

A lightweight, config-driven Python framework for automating recurring technical SEO and GEO (Generative Engine Optimization) checks — indexation monitoring, structured data validation, content decay detection, rank volatility alerts, and AI citation tracking — with optional Claude API summarization and Slack/email/file reporting.

Built to answer: *"How would you automate recurring SEO work using tools like n8n, Claude, or scripts?"* This is the actual working answer.

---

## Why this exists

Most SEO automation ideas stay as one-off scripts you run manually. This framework turns them into **always-on jobs** with three interchangeable ways to trigger them:

1. **Built-in cron scheduler** — run as a long-lived process, no external dependency
2. **n8n / external scheduler** — this tool exposes an HTTP webhook server; n8n just POSTs to it
3. **One-off CLI** — for testing a job or running it from any existing cron/CI pipeline

The heavy data pulls (GSC, GA4, Semrush) and validation logic live in Python. Claude is used only where it adds value: turning a list of flagged URLs into a one-paragraph "here's what's probably happening and what to do about it."

---

## Architecture

```
                 ┌─────────────────┐
   trigger  ───► │   Job Config     │  (config.yaml: schedule, task, params)
 (cron/n8n/CLI)  └────────┬─────────┘
                          │
                          ▼
                 ┌─────────────────┐
                 │   Task Module    │  fetch data → validate/diff/flag
                 │ (5 built-in,     │
                 │  pluggable)      │
                 └────────┬─────────┘
                          │  TaskResult (JSON)
                          ▼
                 ┌─────────────────┐
                 │  Claude API      │  optional: raw data → plain-English
                 │  Summarizer      │  root cause + next action
                 └────────┬─────────┘
                          │
                          ▼
                 ┌─────────────────┐
                 │   Notifier       │  Slack / Email / File (Markdown+JSON)
                 └─────────────────┘
```

---

## Features

- **5 built-in recurring SEO checks**, each independently schedulable:
  | Task | Checks | Typical schedule |
  |---|---|---|
  | `indexation_check` | Crawled-but-not-indexed / excluded URLs via GSC URL Inspection | Weekly |
  | `structured_data_audit` | JSON-LD presence + required-field validation per schema type | On publish (webhook) or every 30 min |
  | `content_decay_scan` | Pages with organic traffic decline vs. trailing baseline | Monthly |
  | `rank_volatility` | Keyword position swings beyond a threshold (Semrush) | Weekly |
  | `ai_citation_check` | Brand/domain citation rate across ChatGPT, Perplexity, Gemini, Claude | Weekly |

- **Pluggable task registry** — add a new check by subclassing `Task` and decorating with `@register("name")`. No changes needed to the scheduler, CLI, or notifier.
- **Three trigger modes**: internal cron (APScheduler), external webhook (Flask, for n8n), or one-off CLI.
- **Claude-powered summarization** — optional per-job flag (`summarize_with_claude: true`) turns raw flagged data into a concise analyst-style explanation.
- **Multi-channel notification** — Slack webhook, SMTP email, and local Markdown+JSON reports, all fired from the same result object.
- **Secrets via environment variables** — `${VAR_NAME}` syntax in `config.yaml` is resolved at load time; nothing sensitive is hardcoded.
- **Fails loud, not silent** — data-source stubs raise `NotImplementedError` with the exact API call needed, instead of returning fake data if you forget to wire up credentials.
- **Tested** — `tests/test_config.py` covers config parsing, env-var resolution, and task registry integrity.

---

## Installation

```bash
git clone https://github.com/indexcraft/seo-recurring-ops.git
cd seo-recurring-ops
pip install -r requirements.txt
cp .env.example .env        # fill in your keys
cp config/config.example.yaml config/config.yaml   # edit jobs/params
```

Load `.env` however your shell/host prefers (e.g. `export $(cat .env | xargs)`, or a process manager like `pm2`/`systemd` with `EnvironmentFile=`).

---

## Quick start

```bash
# See what task types are available
python -m seo_ops.cli list-tasks

# Run a single job once (good for testing)
python -m seo_ops.cli run --job weekly_indexation_check --config config/config.yaml

# Run every enabled job once, in sequence
python -m seo_ops.cli run-all --config config/config.yaml

# Start the long-running cron scheduler (keeps process alive)
python -m seo_ops.cli schedule --config config/config.yaml

# Start the webhook server so n8n / a CMS / CI can trigger jobs on demand
python -m seo_ops.cli serve --config config/config.yaml --port 8080
```

---

## Wiring up real data sources

Every task's data-fetch function is stubbed with `NotImplementedError` and a docstring showing the exact real API call. This is intentional — it keeps the validation/flagging logic testable without live credentials, and fails loudly instead of faking data if you forget to configure something.

| Task | Fetch function to implement | API |
|---|---|---|
| `indexation_check` | `fetch_inspection_data()` in `seo_ops/tasks/indexation_check.py` | Search Console URL Inspection API |
| `content_decay_scan` | `fetch_traffic_series()` in `seo_ops/tasks/content_decay_scan.py` | GA4 Data API |
| `rank_volatility` | `fetch_position_snapshots()` in `seo_ops/tasks/rank_volatility.py` | Semrush Position Tracking API |
| `ai_citation_check` | `check_citations()` in `seo_ops/tasks/ai_citation_check.py` | Your own citation-checking logic (e.g. `ai-citation-tracker`) |
| `structured_data_audit` | Already fully implemented — fetches live HTML and parses JSON-LD directly | — |

Each docstring includes a working code snippet for the relevant Google/Semrush client library — copy it in and point it at your credentials.

---

## Adding a new recurring check

```python
# seo_ops/tasks/my_new_check.py
from seo_ops.core.task_base import Task, TaskResult, register

@register("my_new_check")
class MyNewCheckTask(Task):
    name = "my_new_check"

    def run(self, params):
        # ... fetch + validate ...
        return TaskResult(
            task_name=self.name,
            ok=True,
            summary="Everything looks fine.",
            details=[],
        )
```

Then import it in `seo_ops/tasks/__init__.py`, and reference `my_new_check` as a `task:` in `config.yaml`. No other code changes needed.

---

## Integrating with n8n

Two patterns, pick based on where you want scheduling logic to live:

**Pattern A — n8n is the scheduler, this tool is the worker**
1. Run `python -m seo_ops.cli serve --config config.yaml` (e.g. on a small VM, or containerized).
2. In n8n: `Cron` node → `HTTP Request` node → `POST http://your-host:8080/jobs/<job_name>/run`.
3. Downstream n8n nodes (Slack, Sheets, Notion) consume the JSON response for further routing — useful if you want n8n's branching logic on top of the result rather than this tool's built-in notifiers.

**Pattern B — this tool schedules itself, n8n only consumes output**
1. Run `python -m seo_ops.cli schedule --config config.yaml` as a persistent process (systemd/pm2/Docker).
2. Point `notify: ["slack"]` at an n8n **Webhook** node's Slack-compatible URL, or add a `webhook` notifier (see `seo_ops/core/notifier.py` — same pattern as `notify_slack`) pointed at your n8n webhook.

Pattern A is more flexible if you want n8n to orchestrate multiple tools together; Pattern B is simpler if this framework is the only moving part.

---

## Claude API summarization

Set `summarize_with_claude: true` on any job in `config.yaml`. The raw `TaskResult` JSON (flagged URLs, deltas, counts) is sent to Claude with a system prompt instructing it to act as an SEO analyst and return a short root-cause-plus-next-action summary — this is what gets posted to Slack/email instead of a raw data dump.

If `ANTHROPIC_API_KEY` isn't set or the API call fails, it falls back to the task's own one-line `summary` field, so a missing key never breaks a scheduled run.

---

## Project structure

```
seo-recurring-ops/
├── config/
│   └── config.example.yaml
├── seo_ops/
│   ├── cli.py                    # entrypoint: run / run-all / schedule / serve / list-tasks
│   ├── core/
│   │   ├── config.py             # YAML + env-var loader
│   │   ├── task_base.py          # Task ABC + registry
│   │   ├── scheduler.py          # APScheduler wrapper
│   │   ├── claude_client.py      # Claude API summarization
│   │   └── notifier.py           # Slack / email / file output
│   ├── tasks/
│   │   ├── indexation_check.py
│   │   ├── structured_data_audit.py
│   │   ├── content_decay_scan.py
│   │   ├── rank_volatility.py
│   │   └── ai_citation_check.py
│   └── api/
│       └── webhook_server.py     # Flask server for n8n triggers
├── tests/
│   └── test_config.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## Design decisions (for interview / review context)

- **Registry pattern over hardcoded task list**: adding a check never requires touching the scheduler, CLI, or config loader — reduces regression risk as the tool grows.
- **Data fetch separated from validation logic**: every task's core logic (flagging, diffing, thresholding) is unit-testable without live API credentials; only the fetch function needs mocking.
- **Claude used selectively, not everywhere**: structured/numeric tasks (indexation counts, JSON-LD errors) are already human-readable as-is; Claude is reserved for judgment calls (why did this happen, what pattern do these share) where it earns its cost.
- **Notifier failures are non-fatal**: a broken Slack webhook or SMTP config degrades gracefully (logged, other channels still fire) instead of crashing the whole job.
- **Two trigger paths (internal cron vs. n8n webhook) instead of one**: acknowledges that in a real team, scheduling ownership varies — sometimes it's a marketing ops person's n8n instance, sometimes it's a dedicated cron box. The tool doesn't force one.

---

## License

MIT
