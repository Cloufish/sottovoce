from whisperx_transcriber import settings as s
from whisperx_transcriber.profiles import Profile


def test_missing_file_gives_defaults(tmp_path):
    loaded, warning = s.load(tmp_path / "settings.json")
    assert warning is None
    assert loaded.profiles == [] and loaded.scan_minutes == 10 and loaded.idle_minutes == 10
    assert loaded.env_path == "~/whisperx-312"


def test_round_trip(tmp_path):
    path = tmp_path / "new" / "settings.json"
    original = s.Settings(profiles=[Profile("Żółty", None, [r"\\nas\x\Été à la plage"])], scan_minutes=5)
    s.save(original, path)
    loaded, warning = s.load(path)
    assert loaded == original and warning is None
    assert [p.name for p in path.parent.iterdir()] == ["settings.json"]


def test_damaged_file_is_kept_and_reported(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"profiles": [', encoding="utf-8")
    loaded, warning = s.load(path)
    assert loaded == s.Settings()
    assert "settings.json.broken" in warning
    assert (tmp_path / "settings.json.broken").read_text(encoding="utf-8") == '{"profiles": ['


def test_wrong_types_count_as_damaged(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"profiles": [{"name": 3}]}', encoding="utf-8")
    loaded, warning = s.load(path)
    assert loaded == s.Settings() and warning


def test_unknown_and_missing_keys_are_fine(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"scan_minutes": 3, "from_the_future": 1}', encoding="utf-8")
    loaded, warning = s.load(path)
    assert loaded.scan_minutes == 3 and warning is None


def test_an_unknown_model_falls_back(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"model": "from-the-future", "scan_minutes": 3}', encoding="utf-8")
    loaded, warning = s.load(path)
    assert loaded.model == "cohere" and loaded.scan_minutes == 3 and warning is None
