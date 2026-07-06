"""
Flags pages whose organic traffic has declined significantly against
their own trailing baseline. Data source is GA4 (or GSC clicks) --
pluggable via fetch_traffic_series().

Decay logic: for each URL, compare the most recent `recent_window_days`
average to the prior `baseline_window_days` average. Flag if the drop
exceeds `decline_threshold_pct`.
"""

from typing import Any, Dict, List

from seo_ops.core.task_base import Task, TaskResult, register


def fetch_traffic_series(property_id: str, urls: List[str], days: int, credentials_path: str) -> Dict[str, List[float]]:
    """
    Real implementation: GA4 Data API `runReport`, dimension=pagePath,
    metric=screenPageViews or sessions, dated daily over `days`.

    Example:
        from google.analytics.data_v1beta import BetaAnalyticsDataClient
        from google.analytics.data_v1beta.types import RunReportRequest, DateRange, Dimension, Metric
        client = BetaAnalyticsDataClient.from_service_account_file(credentials_path)
        request = RunReportRequest(
            property=f"properties/{property_id}",
            dimensions=[Dimension(name="pagePath"), Dimension(name="date")],
            metrics=[Metric(name="screenPageViews")],
            date_ranges=[DateRange(start_date=f"{days}daysAgo", end_date="today")],
        )
        response = client.run_report(request)
        # ... reshape into {url: [daily_values]}

    Returns a dict: {url: [daily_pageviews, oldest -> newest]}
    """
    raise NotImplementedError(
        "Wire this up to the GA4 Data API (see docstring) or your analytics source."
    )


def _avg(values: List[float]) -> float:
    return sum(values) / len(values) if values else 0.0


@register("content_decay_scan")
class ContentDecayScanTask(Task):
    name = "content_decay_scan"

    def run(self, params: Dict[str, Any]) -> TaskResult:
        property_id = params["property_id"]
        urls = params["urls"]
        credentials_path = params.get("credentials_path", "")
        baseline_days = params.get("baseline_window_days", 90)
        recent_days = params.get("recent_window_days", 14)
        threshold_pct = params.get("decline_threshold_pct", 20)

        try:
            series = fetch_traffic_series(
                property_id, urls, baseline_days, credentials_path
            )
        except NotImplementedError as exc:
            return TaskResult(task_name=self.name, ok=False, summary=f"Not configured: {exc}")

        decayed = []
        for url, daily_values in series.items():
            if len(daily_values) < recent_days + 1:
                continue
            recent = daily_values[-recent_days:]
            baseline = daily_values[: -recent_days][-baseline_days:]
            baseline_avg = _avg(baseline)
            recent_avg = _avg(recent)
            if baseline_avg == 0:
                continue
            decline_pct = (baseline_avg - recent_avg) / baseline_avg * 100
            if decline_pct >= threshold_pct:
                decayed.append({
                    "url": url,
                    "baseline_avg_daily": round(baseline_avg, 1),
                    "recent_avg_daily": round(recent_avg, 1),
                    "decline_pct": round(decline_pct, 1),
                })

        decayed.sort(key=lambda r: r["decline_pct"], reverse=True)
        ok = len(decayed) == 0
        summary = f"{len(decayed)} page(s) declined ≥{threshold_pct}% vs baseline."

        return TaskResult(
            task_name=self.name,
            ok=ok,
            summary=summary,
            details=decayed,
            raw={"urls_checked": len(series)},
        )
