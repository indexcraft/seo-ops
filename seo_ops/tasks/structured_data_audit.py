"""
Crawls a list of pages, extracts JSON-LD blocks, and validates them
against minimal required-field rules per schema type. Designed to run
on every publish/update (triggered via n8n webhook on CMS save) as a
pre-publish gate, or on a full-site schedule to catch regressions.
"""

import json
from typing import Any, Dict, List

import requests
from bs4 import BeautifulSoup

from seo_ops.core.task_base import Task, TaskResult, register

REQUIRED_FIELDS = {
    "Article": ["headline", "author", "datePublished", "image"],
    "FAQPage": ["mainEntity"],
    "BreadcrumbList": ["itemListElement"],
    "WebPage": ["name", "url"],
    "Product": ["name", "offers"],
}


def extract_json_ld(html: str) -> List[Dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    blocks = []
    for tag in soup.find_all("script", {"type": "application/ld+json"}):
        try:
            data = json.loads(tag.string or "{}")
        except json.JSONDecodeError:
            blocks.append({"_parse_error": True, "raw": (tag.string or "")[:200]})
            continue
        # @graph pages have multiple entities in one block
        if isinstance(data, dict) and "@graph" in data:
            blocks.extend(data["@graph"])
        elif isinstance(data, list):
            blocks.extend(data)
        else:
            blocks.append(data)
    return blocks


def validate_block(block: Dict[str, Any]) -> List[str]:
    if block.get("_parse_error"):
        return ["Invalid JSON-LD syntax"]
    schema_type = block.get("@type")
    if isinstance(schema_type, list):
        schema_type = schema_type[0] if schema_type else None
    required = REQUIRED_FIELDS.get(schema_type, [])
    missing = [field for field in required if field not in block]
    return [f"Missing required field '{f}' for @type={schema_type}" for f in missing]


@register("structured_data_audit")
class StructuredDataAuditTask(Task):
    name = "structured_data_audit"

    def run(self, params: Dict[str, Any]) -> TaskResult:
        urls = params["urls"]
        timeout = params.get("timeout", 15)

        issues = []
        pages_checked = 0

        for url in urls:
            pages_checked += 1
            try:
                resp = requests.get(url, timeout=timeout)
                resp.raise_for_status()
            except requests.RequestException as exc:
                issues.append({"url": url, "errors": [f"Fetch failed: {exc}"]})
                continue

            blocks = extract_json_ld(resp.text)
            if not blocks:
                issues.append({"url": url, "errors": ["No JSON-LD found"]})
                continue

            page_errors = []
            for block in blocks:
                page_errors.extend(validate_block(block))
            if page_errors:
                issues.append({"url": url, "errors": page_errors})

        ok = len(issues) == 0
        summary = f"{len(issues)}/{pages_checked} pages have structured data issues."

        return TaskResult(
            task_name=self.name,
            ok=ok,
            summary=summary,
            details=issues,
            raw={"pages_checked": pages_checked},
        )
