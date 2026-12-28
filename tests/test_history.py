from whisperx_transcriber.history import History

DAY = 24 * 3600


def test_failed_file_waits_a_day_or_a_change(tmp_path):
    h = History(tmp_path / "history.json")
    assert h.allows(r"C:\a.mp3", 5, now=0)
    h.record(r"C:\a.mp3", 5, "failed", "broken", now=100)
    assert not h.allows(r"c:\A.mp3", 5, now=200)
    assert h.allows(r"C:\a.mp3", 6, now=200)
    assert h.allows(r"C:\a.mp3", 5, now=100 + DAY)


def test_cancelled_file_waits_for_a_change(tmp_path):
    h = History(tmp_path / "history.json")
    h.record(r"C:\a.mp3", 5, "cancelled", "", now=100)
    assert not h.allows(r"C:\a.mp3", 5, now=100 + 50 * DAY)
    assert h.allows(r"C:\a.mp3", 6, now=101)


def test_survives_a_restart_and_forgets(tmp_path):
    History(tmp_path / "history.json").record(r"C:\ż.mp3", 5, "failed", "why", now=100)
    h = History(tmp_path / "history.json")
    assert not h.allows(r"C:\ż.mp3", 5, now=200)
    assert [(e.path, e.kind, e.reason) for e in h.entries()] == [(r"C:\ż.mp3", "failed", "why")]
    h.forget(r"C:\ż.mp3")
    assert History(tmp_path / "history.json").entries() == []


def test_damaged_history_starts_empty(tmp_path):
    (tmp_path / "history.json").write_text("nope")
    assert History(tmp_path / "history.json").entries() == []
