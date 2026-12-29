import os
import time

import pytest

from whisperx_transcriber.profiles import Profile
from whisperx_transcriber.scanner import extended, is_media, media_in, scan, subtitles_beside

NOW = time.time()


def make(path, age=3600):
    os.makedirs(extended(os.path.dirname(str(path))), exist_ok=True)
    with open(extended(str(path)), "w"):
        pass
    os.utime(extended(str(path)), (NOW - age, NOW - age))
    return str(path)


def names(result):
    return [os.path.basename(f.path) for f in result.files]


def test_finds_media_without_subtitles(tmp_path):
    make(tmp_path / "a.mp3")
    make(tmp_path / "b.mkv"), make(tmp_path / "b.srt")
    make(tmp_path / "c.mp4"), make(tmp_path / "c.fr.srt")
    make(tmp_path / "d.MP4"), make(tmp_path / "d2.srt")
    make(tmp_path / "notes.txt")
    result = scan([Profile("P", "fr", [str(tmp_path)])], now=NOW)
    assert names(result) == ["a.mp3", "d.MP4"]
    assert result.files[0].path == str(tmp_path / "a.mp3")
    assert result.files[0].profile == "P" and result.files[0].language == "fr"


def test_recent_files_wait(tmp_path):
    make(tmp_path / "new.mp3", age=60)
    make(tmp_path / "old.mp3", age=901)
    assert names(scan([Profile("P", "fr", [str(tmp_path)])], now=NOW)) == ["old.mp3"]


def test_skipped_folders_and_temporary_files(tmp_path):
    for folder in ("metadata", "Extras", "trailers", "featurettes", ".stversions"):
        make(tmp_path / folder / "x.mp3")
    make(tmp_path / "~syncthing~x.mp3")
    make(tmp_path / ".hidden.mp3")
    assert scan([Profile("P", "fr", [str(tmp_path)])], now=NOW).files == []


def test_nested_folder_is_scanned_once_with_its_own_profile(tmp_path):
    make(tmp_path / "a.mp3"), make(tmp_path / "Course" / "b.mp3")
    result = scan([Profile("French", "fr", [str(tmp_path)]),
                   Profile("Mixed", None, [str(tmp_path / "course")])], now=NOW)
    assert sorted((os.path.basename(f.path), f.profile, f.language) for f in result.files) == [
        ("a.mp3", "French", "fr"), ("b.mp3", "Mixed", None)]


def test_missing_folder_is_reported_and_the_rest_is_scanned(tmp_path):
    make(tmp_path / "here" / "a.mp3")
    gone = str(tmp_path / "gone")
    result = scan([Profile("P", "fr", [gone, str(tmp_path / "here")])], now=NOW)
    assert result.unavailable == [gone] and names(result) == ["a.mp3"]


@pytest.mark.parametrize("name", ["Żółć i 100% #1.mp3", "L'été – «déjà».m4b", "book 🎧 [x9_-Z].opus"])
def test_unusual_names(tmp_path, name):
    path = make(tmp_path / name)
    assert [f.path for f in scan([Profile("P", None, [str(tmp_path)])], now=NOW).files] == [path]


def test_paths_over_260_characters(tmp_path):
    path = make(tmp_path.joinpath(*["long folder name " + "x" * 40] * 6) / "a.mp3")
    assert len(path) > 300
    assert [f.path for f in scan([Profile("P", None, [str(tmp_path)])], now=NOW).files] == [path]
    assert subtitles_beside(path) == []


def test_subtitles_beside(tmp_path):
    path = make(tmp_path / "a.b.mp3")
    assert subtitles_beside(path) == []
    make(tmp_path / "a.b.srt"), make(tmp_path / "a.b.DE.SRT"), make(tmp_path / "a.srt")
    assert subtitles_beside(path) == ["a.b.DE.SRT", "a.b.srt"]


def test_is_media():
    assert is_media(r"C:\x\a.M4B") and not is_media(r"C:\x\a.pdf")


def test_extended_paths():
    assert extended(r"C:\a") == "\\\\?\\C:\\a"
    assert extended(r"\\nas\m\a") == "\\\\?\\UNC\\nas\\m\\a"
    assert extended("//nas/m/a") == "\\\\?\\UNC\\nas\\m\\a"
    assert extended("\\\\?\\C:\\a") == "\\\\?\\C:\\a"


def test_dates_come_with_the_folder_listing(tmp_path, monkeypatch):
    """Asking for them one by one takes minutes on a network share."""
    for i in range(3):
        (tmp_path / f"{i}.mp3").write_bytes(b"x")
    wanted = {str(p): p.stat().st_mtime for p in tmp_path.iterdir()}

    def slow(path):
        raise AssertionError("asked for the date of one file")
    monkeypatch.setattr("os.path.getmtime", slow)
    assert dict(media_in(str(tmp_path))) == wanted
