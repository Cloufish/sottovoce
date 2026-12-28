from whisperx_transcriber.worker.srt import to_srt, write_srt


def test_format_matches_the_original_script():
    segments = [{"start": 0.0, "end": 1.2345, "text": " Bonjour. "},
                {"start": 3661.5, "end": 3662.0, "text": "Ça va ?"}]
    assert to_srt(segments) == ("1\n00:00:00,000 --> 00:00:01,234\nBonjour.\n\n"
                                "2\n01:01:01,500 --> 01:01:02,000\nÇa va ?\n")


def test_empty_and_untimed_segments_are_left_out():
    assert to_srt([{"start": 0, "end": 1, "text": "  "}, {"start": None, "end": 1, "text": "a"},
                   {"start": 1, "end": 2, "text": "b"}]) == "1\n00:00:01,000 --> 00:00:02,000\nb\n"
    assert to_srt([]) == ""


def test_write_leaves_no_part_file(tmp_path):
    write_srt(str(tmp_path / "ż.srt"), "é\n")
    assert [p.name for p in tmp_path.iterdir()] == ["ż.srt"]
    assert (tmp_path / "ż.srt").read_bytes() == "é\n".encode()
