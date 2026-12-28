import os
from datetime import datetime

from whisperx_transcriber.logs import DailyLog


def test_one_file_per_day_kept_30_days(tmp_path):
    old, recent, other = tmp_path / "2025-11-01.log", tmp_path / "2025-12-20.log", tmp_path / "keep.txt"
    for f in (old, recent, other):
        f.write_text("x")
    now = [datetime(2026, 1, 1, 23, 59, 58)]
    log = DailyLog(tmp_path, clock=lambda: now[0])
    log.write("première")
    now[0] = datetime(2026, 1, 2, 0, 0, 1)
    log.write("two")
    assert (tmp_path / "2026-01-01.log").read_text(encoding="utf-8") == "2026-01-01 23:59:58 première\n"
    assert log.today() == "2026-01-02 00:00:01 two\n"
    assert not old.exists() and recent.exists() and other.exists()
