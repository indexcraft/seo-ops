"""
Importing this package registers every built-in task with
seo_ops.core.task_base.TASK_REGISTRY via the @register decorator.
Add new task modules here as they're created.
"""

from seo_ops.tasks import (  # noqa: F401
    indexation_check,
    structured_data_audit,
    content_decay_scan,
    rank_volatility,
    ai_citation_check,
)
