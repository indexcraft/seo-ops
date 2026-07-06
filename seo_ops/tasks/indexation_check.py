"""
Checks a list of URLs (typically pulled from your sitemap) against
Google Search Console's URL Inspection API and flags anything that is
crawled but not indexed, or blocked/excluded.

Data source is pluggable: `fetch_inspection_data()` is the only
function you need to point at a real GSC connection. It's stubbed here
with a clear interface so the task logic itself (flagging + grouping)
can be tested without live credentials.
"""

from collections import Counter
from typing import Any, Dict, List

from seo_ops.core.task_base import Task, TaskResult, register

NON_INDEXED_VERDICTS = {
    "CRAWLED_NOT_INDEXED",
    "DISCOVERED_NOT_INDEXED",
    "EXCLUDED",
    "URL_IS_UNKNOWN_TO_GOOGLE",
}


def fetch_inspection_data(site_url: str, urls: List[str], credentials_path: str) -> List[Dict[str, Any]]:
    """
    Real implementation should call the Search Console API:
      https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect

    Example (using google-api-python-client):
        from googleapiclient.discovery import build
        from google.oauth2 import service_account
        creds = service_account.Credentials.from_service_account_file(
            credentials_path, scopes=["https://www.googleapis.com/auth/webmasters.readonly"]
        )
        service = build("searchconsole", "v1", credentials=creds)
        results = []
        for url in urls:
            resp = service.urlInspection().index().inspect(
                body={"inspectionUrl": url, "siteUrl": site_url}
            ).execute()
            verdict = resp["inspectionResult"]["indexStatusResult"]["verdict"]
            results.append({"url": url, "verdict": verdict})
        return results

    This stub raises so misconfiguration fails loudly instead of
    silently reporting fake data.
    """
    raise NotImplementedError(
        "Wire this up to the Search Console API (see docstring) or replace "
        "with your own crawl-status data source."
    )


@register("indexation_check")
class IndexationCheckTask(Task):
    name = "indexation_check"

    def run(self, params: Dict[str, Any]) -> TaskResult:
        site_url = params["site_url"]
        urls = params["urls"]
        credentials_path = params.get("credentials_path", "")

        try:
            inspections = fetch_inspection_data(site_url, urls, credentials_path)
        except NotImplementedError as exc:
            return TaskResult(
                task_name=self.name,
                ok=False,
                summary=f"Not configured: {exc}",
            )

        flagged = [row for row in inspections if row["verdict"] in NON_INDEXED_VERDICTS]
        verdict_counts = Counter(row["verdict"] for row in inspections)

        ok = len(flagged) == 0
        summary = (
            f"{len(flagged)}/{len(inspections)} URLs not indexed. "
            f"Breakdown: {dict(verdict_counts)}"
        )

        return TaskResult(
            task_name=self.name,
            ok=ok,
            summary=summary,
            details=flagged,
            raw={"verdict_counts": dict(verdict_counts), "total_checked": len(inspections)},
        )
