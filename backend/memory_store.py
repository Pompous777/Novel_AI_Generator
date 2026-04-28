from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class MemoryStore:
    """In-memory layered memory for generation sessions."""

    long_term: dict[str, Any] = field(default_factory=dict)
    episodic: list[dict[str, Any]] = field(default_factory=list)
    working_set: dict[str, Any] = field(default_factory=dict)
    version: int = 0

    def reset_for_session(self) -> None:
        self.episodic.clear()
        self.working_set.clear()
        self.version += 1

    def upsert_long_term(self, key: str, value: Any) -> None:
        self.long_term[key] = value
        self.version += 1

    def append_episode(self, summary: str, payload: dict[str, Any] | None = None) -> None:
        self.episodic.append(
            {
                "ts": datetime.now().isoformat(timespec="seconds"),
                "summary": summary,
                "payload": payload or {},
                "version": self.version,
            }
        )
        self.version += 1

    def set_working(self, key: str, value: Any) -> None:
        self.working_set[key] = value
        self.version += 1

    def snapshot(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "long_term": dict(self.long_term),
            "episodic": list(self.episodic[-5:]),
            "working_set": dict(self.working_set),
        }
