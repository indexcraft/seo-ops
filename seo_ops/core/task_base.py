"""
Base class every task plugs into, plus a simple registry so new tasks
can be added without touching the scheduler or CLI.

To add a new recurring SEO check:
  1. Subclass Task
  2. Implement run(self, params) -> TaskResult
  3. Decorate with @register("your_task_name")
  4. Reference "your_task_name" in config.yaml
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List

TASK_REGISTRY: Dict[str, type] = {}


def register(task_name: str):
    def _wrap(cls):
        TASK_REGISTRY[task_name] = cls
        return cls
    return _wrap


@dataclass
class TaskResult:
    task_name: str
    ok: bool
    summary: str                       # one-line human summary
    details: List[Dict[str, Any]] = field(default_factory=list)  # row-level data
    raw: Dict[str, Any] = field(default_factory=dict)             # anything extra
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_name": self.task_name,
            "ok": self.ok,
            "summary": self.summary,
            "details": self.details,
            "raw": self.raw,
            "generated_at": self.generated_at,
        }


class Task(ABC):
    name: str = "base_task"

    @abstractmethod
    def run(self, params: Dict[str, Any]) -> TaskResult:
        """Execute the task and return a structured TaskResult."""
        raise NotImplementedError


def get_task(task_name: str) -> Task:
    if task_name not in TASK_REGISTRY:
        raise ValueError(
            f"Unknown task '{task_name}'. Registered tasks: {list(TASK_REGISTRY.keys())}"
        )
    return TASK_REGISTRY[task_name]()
