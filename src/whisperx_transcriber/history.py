"""Remembers files that failed or were cancelled, so a scan doesn't bring
them straight back."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from .profiles import path_key
from .settings import write_json

RETRY_FAILED_AFTER = 24 * 3600


@dataclass
class Entry:
    path: str
    mtime: float
    kind: str  # "failed" or "cancelled"
    reason: str
    when: float


class History:
    def __init__(self, file: Path):
        self._file = file
        self._entries: dict[str, Entry] = {}
        try:
            for item in json.loads(file.read_text(encoding="utf-8")):
                entry = Entry(**item)
                self._entries[path_key(entry.path)] = entry
        except (OSError, ValueError, TypeError, AttributeError):
            self._entries = {}

    def _save(self) -> None:
        write_json(self._file, [asdict(e) for e in self._entries.values()])

    def record(self, path: str, mtime: float, kind: str, reason: str, now: float) -> None:
        self._entries[path_key(path)] = Entry(path, mtime, kind, reason, now)
        self._save()

    def allows(self, path: str, mtime: float, now: float) -> bool:
        entry = self._entries.get(path_key(path))
        if entry is None or entry.mtime != mtime:
            return True
        return entry.kind == "failed" and now - entry.when >= RETRY_FAILED_AFTER

    def forget(self, path: str) -> None:
        if self._entries.pop(path_key(path), None):
            self._save()

    def entries(self) -> list[Entry]:
        return list(self._entries.values())
