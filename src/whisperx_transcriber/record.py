"""A list of everything the app transcribed and with which model, kept for
good. Nothing in an .srt says what made it."""

from datetime import datetime
from pathlib import Path

HEADER = "Date\tModel\tLanguage\tSubtitles\n"


class Record:
    def __init__(self, file: Path):
        self.file = file

    def create(self) -> None:
        if not self.file.exists():
            self.file.parent.mkdir(parents=True, exist_ok=True)
            self.file.write_text(HEADER, encoding="utf-8", newline="\n")

    def add(self, when: datetime, model: str, language: str | None, subtitles: str) -> None:
        self.create()
        with open(self.file, "a", encoding="utf-8", newline="\n") as f:
            f.write(f"{when:%Y-%m-%d %H:%M}\t{model}\t{language or 'auto'}\t{subtitles}\n")
