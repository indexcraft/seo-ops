"""
Scheduled wrapper around a GEO citation-checking routine: for a set of
target queries, checks whether your domain/brand is cited in AI
answers (ChatGPT, Perplexity, Gemini, Claude, Copilot) and tracks the
trend over time.

If you already have a citation-checking function (e.g. from
indexcraft/ai-citation-tracker), import and call it directly inside
check_citations() below instead of re-implementing the logic here --
this task is just the scheduling/trend-tracking wrapper.
"""

from typing import Any, Dict, List

from seo_ops.core.task_base import Task, TaskResult, register


def check_citations(queries: List[str], domain: str, engines: List[str]) -> List[Dict[str, Any]]:
    """
    Plug in your existing citation-tracker logic here, e.g.:
        from ai_citation_tracker.checker import check_query
        return [check_query(q, domain, engines) for q in queries]

    Expected return shape per query:
        {"query": str, "engine": str, "cited": bool, "position": int|None, "snippet": str|None}
    """
    raise NotImplementedError(
        "Wire this up to your ai-citation-tracker module or equivalent."
    )


@register("ai_citation_check")
class AICitationCheckTask(Task):
    name = "ai_citation_check"

    def run(self, params: Dict[str, Any]) -> TaskResult:
        queries = params["queries"]
        domain = params["domain"]
        engines = params.get("engines", ["chatgpt", "perplexity", "gemini", "claude"])

        try:
            results = check_citations(queries, domain, engines)
        except NotImplementedError as exc:
            return TaskResult(task_name=self.name, ok=False, summary=f"Not configured: {exc}")

        cited = [r for r in results if r.get("cited")]
        missed = [r for r in results if not r.get("cited")]

        ok = len(missed) == 0
        citation_rate = round(len(cited) / len(results) * 100, 1) if results else 0
        summary = f"Cited in {len(cited)}/{len(results)} checks ({citation_rate}%) across {engines}."

        return TaskResult(
            task_name=self.name,
            ok=ok,
            summary=summary,
            details=missed,
            raw={"citation_rate_pct": citation_rate, "total_checks": len(results)},
        )
