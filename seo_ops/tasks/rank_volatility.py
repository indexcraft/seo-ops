"""
Compares this week's keyword positions against last week's (Semrush
Position Tracking) and flags significant moves, up or down. Designed
to run weekly and alert only on signal, not noise.
"""

from typing import Any, Dict, List

from seo_ops.core.task_base import Task, TaskResult, register


def fetch_position_snapshots(project_id: str, api_key: str) -> List[Dict[str, Any]]:
    """
    Real implementation: Semrush Position Tracking API
    (report type = "tracking_position_organic" or similar), returning
    current and previous position per keyword.

    Returns: [{"keyword": str, "url": str, "position_now": int, "position_prev": int}, ...]
    """
    raise NotImplementedError(
        "Wire this up to the Semrush Position Tracking API / Semrush MCP connector."
    )


@register("rank_volatility")
class RankVolatilityTask(Task):
    name = "rank_volatility"

    def run(self, params: Dict[str, Any]) -> TaskResult:
        project_id = params["project_id"]
        api_key = params.get("api_key", "")
        move_threshold = params.get("position_move_threshold", 5)

        try:
            snapshots = fetch_position_snapshots(project_id, api_key)
        except NotImplementedError as exc:
            return TaskResult(task_name=self.name, ok=False, summary=f"Not configured: {exc}")

        movers = []
        for row in snapshots:
            delta = row["position_prev"] - row["position_now"]  # positive = improved
            if abs(delta) >= move_threshold:
                movers.append({**row, "delta": delta, "direction": "up" if delta > 0 else "down"})

        movers.sort(key=lambda r: abs(r["delta"]), reverse=True)
        ok = all(m["direction"] == "up" for m in movers) if movers else True
        summary = f"{len(movers)} keyword(s) moved ≥{move_threshold} positions."

        return TaskResult(
            task_name=self.name,
            ok=ok,
            summary=summary,
            details=movers,
            raw={"keywords_checked": len(snapshots)},
        )
