"""One log file per day, kept for 30 days."""

import re
from datetime import datetime, timedelta
from pathlib import Path

KEEP_DAYS = 30


class DailyLog:
    def __init__(self, folder: Path, clock=datetime.now):
        self.folder = folder
        self._clock = clock
        self._pruned_on = None

    def _file(self) -> Path:
        return self.folder / f"{self._clock():%Y-%m-%d}.log"

    def write(self, message: str) -> str:
        now = self._clock()
        line = f"{now:%Y-%m-%d %H:%M:%S} {message}"
        self.folder.mkdir(parents=True, exist_ok=True)
        if self._pruned_on != now.date():
            self._pruned_on = now.date()
            self._prune(f"{now - timedelta(days=KEEP_DAYS):%Y-%m-%d}")
        with open(self._file(), "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
        return line

    def _prune(self, oldest: str) -> None:
        for file in self.folder.iterdir():
            if re.fullmatch(r"\d{4}-\d\d-\d\d\.log", file.name) and file.stem < oldest:
                file.unlink(missing_ok=True)

    def today(self) -> str:
        try:
            return self._file().read_text(encoding="utf-8")
        except FileNotFoundError:
            return ""
