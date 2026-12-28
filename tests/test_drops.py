from whisperx_transcriber.drops import examine


def test_examine(tmp_path):
    for name in ("a.mp3", "b.mp3", "b.srt", "notes.txt", "dir/c.mkv", "dir/d.mkv", "dir/d.fr.srt", "empty/x.txt"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).touch()
    result = examine([str(tmp_path / n) for n in ("a.mp3", "b.mp3", "notes.txt", "dir", "empty", "gone.mp3")])
    assert result.new == [str(tmp_path / "a.mp3"), str(tmp_path / "dir" / "c.mkv")]
    assert result.with_subtitles == [str(tmp_path / "b.mp3")]
    assert [(p.rsplit("\\", 1)[1], why) for p, why in result.skipped] == [
        ("notes.txt", "not an audio or video file"), ("empty", "no media without subtitles inside"),
        ("gone.mp3", "file not found")]
