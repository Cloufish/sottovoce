from datetime import datetime

from whisperx_transcriber.jobqueue import JobQueue, PauseRule
from whisperx_transcriber.scanner import Found


def found(*names):
    return [Found(rf"C:\w\{n}", "French", "fr", 1.0) for n in names]


def names(jobs):
    return [j.path.rsplit("\\", 1)[1] for j in jobs]


def test_dropped_files_go_first_in_drop_order():
    q = JobQueue()
    q.sync_watched(found("w1", "w2"))
    q.add_dropped(r"C:\d\d1", "German", "de")
    q.add_dropped(r"C:\d\d2", "German", "de")
    assert names(q.waiting()) == ["d1", "d2", "w1", "w2"]
    job = q.next()
    assert names([job]) == ["d1"] and q.running is job and job.status == "running"
    assert q.next() is None


def test_dropping_a_waiting_file_moves_it_ahead():
    q = JobQueue()
    q.sync_watched(found("w1", "w2"))
    job = q.add_dropped(r"c:\W\w2", "German", "de", overwrite=True)
    assert names(q.waiting()) == ["w2", "w1"]
    assert job.language == "de" and job.overwrite


def test_dropping_the_running_file_does_nothing():
    q = JobQueue()
    q.sync_watched(found("w1"))
    q.next()
    assert q.add_dropped(r"C:\w\w1", "German", "de") is None and q.waiting() == []


def test_sync_follows_the_folders():
    q = JobQueue()
    q.add_dropped(r"C:\d\d1", "German", "de")
    q.sync_watched(found("a", "b", "c"))
    q.finish(q.next(), "done")
    running = q.next()
    kept = q.waiting()[0]
    q.sync_watched(found("a", "b", "new"))
    assert names(q.waiting()) == ["b", "new"] and q.waiting()[0] is kept
    assert q.running is running and names(q.finished("done")) == ["d1"]


def test_a_file_found_again_replaces_its_old_result():
    q = JobQueue()
    q.sync_watched(found("a"))
    q.finish(q.next(), "failed", "why")
    assert q.finished("failed")[0].message == "why"
    q.sync_watched(found("a"))
    assert q.finished("failed") == [] and names(q.waiting()) == ["a"]


def test_requeued_file_is_first_even_before_dropped_ones():
    q = JobQueue()
    q.sync_watched(found("a", "b"))
    job = q.next()
    q.add_dropped(r"C:\d\d1", "German", "de")
    q.requeue(job)
    assert q.running is None and names(q.waiting()) == ["a", "d1", "b"]


def test_cancel_waiting_and_retry():
    q = JobQueue()
    q.sync_watched(found("a", "b"))
    job = q.waiting()[1]
    q.cancel(job)
    assert job.status == "cancelled" and names(q.waiting()) == ["a"]
    q.retry(job)
    assert job.status == "waiting" and names(q.waiting()) == ["b", "a"] and q.finished("cancelled") == []


NOON = datetime(2026, 1, 1, 12, 0)


def test_pause_and_resume():
    p = PauseRule()
    assert not p.blocks(NOON) and p.describe() == ""
    p.pause()
    assert p.blocks(NOON) and p.describe() == "Paused"
    p.resume()
    assert not p.blocks(NOON)


def test_pause_after_current_and_after_n():
    p = PauseRule()
    p.after(1)
    assert not p.blocks(NOON) and p.describe() == "Pauses after this file"
    p.file_finished()
    assert p.blocks(NOON)
    p.after(2)
    assert not p.blocks(NOON) and p.describe() == "Pauses after 2 files"
    p.file_finished()
    assert not p.blocks(NOON)
    p.file_finished()
    assert p.blocks(NOON)


def test_pause_at_a_time():
    p = PauseRule()
    p.at(NOON.replace(hour=18, minute=5))
    assert not p.blocks(NOON) and p.describe() == "Pauses at 18:05"
    assert p.blocks(NOON.replace(hour=18, minute=5))
    assert p.blocks(NOON.replace(hour=23)) and p.describe() == "Paused"
