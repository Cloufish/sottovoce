import os
import threading
import time
from pathlib import Path

from whisperx_transcriber import controller as controller_module
from whisperx_transcriber.environment import Check
from whisperx_transcriber.legacy import Legacy
from whisperx_transcriber.profiles import Profile
from whisperx_transcriber.scanner import scan


def names(jobs):
    return [os.path.basename(j.path) for j in jobs]


def srt(path):
    return Path(path).with_suffix(".srt")


def test_watched_file_is_transcribed(world, qtbot):
    path = world.media("a.mp3", world.watched)
    c = world.controller()
    c.start()
    qtbot.waitUntil(lambda: names(c.queue.finished("done")) == ["a.mp3"], timeout=8000)
    assert srt(path).read_text() == "fr\n"
    assert "3 subtitles" in c.queue.finished("done")[0].message
    log = c.log.today()
    assert "Transcribing [fr]" in log and "saved 3 subtitles" in log


def test_dropped_file_uses_the_chosen_profile_unless_its_folder_has_one(world, qtbot):
    outside, inside = world.media("d.mp3"), world.media("w.mp3", world.watched, age=1)
    c = world.controller()
    c.start()
    c.drop([outside, inside], "German")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 2, timeout=8000)
    assert srt(outside).read_text() == "de\n" and srt(inside).read_text() == "fr\n"


def test_failure_is_remembered_and_the_queue_goes_on(world, qtbot):
    world.media("a fail.mp3", world.watched), world.media("b.mp3", world.watched)
    c = world.controller()
    c.start()
    qtbot.waitUntil(lambda: names(c.queue.finished("done")) == ["b.mp3"], timeout=8000)
    failed = c.queue.finished("failed")
    assert names(failed) == ["a fail.mp3"] and failed[0].message == "Invalid data found"
    with qtbot.waitSignal(c.scanned, timeout=5000):
        c.scan_now()
    assert c.queue.waiting() == [] and c.queue.running is None

    again = world.controller()
    assert names(again.queue.finished("failed")) == ["a fail.mp3"]


def test_worker_crash_is_retried_once(world, qtbot):
    path = world.media("crash-once.mp3")
    c = world.controller()
    c.start()
    c.drop([path], "German")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=10000)


def test_repeated_crash_fails_the_file_and_the_queue_goes_on(world, qtbot):
    c = world.controller()
    c.start()
    c.drop([world.media("crash-always.mp3"), world.media("next.mp3")], "German")
    qtbot.waitUntil(lambda: names(c.queue.finished("done")) == ["next.mp3"], timeout=12000)
    failed = c.queue.finished("failed")
    assert names(failed) == ["crash-always.mp3"] and "CUDA driver went away" in failed[0].message


def test_a_worker_that_never_starts_is_given_up_on(world, qtbot):
    (world.state / "never-ready").touch()
    c = world.controller()
    c.start()
    c.drop([world.media("a.mp3")], "German")
    qtbot.waitUntil(lambda: c.status()[0] == "problem", timeout=12000)
    assert "cannot import whisperx" in c.status()[1]
    assert names(c.queue.waiting()) == ["a.mp3"]
    (world.state / "never-ready").unlink()
    c.check_environment()
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)


def test_file_wsl_cannot_reach_is_copied(world, qtbot):
    path = world.media("far.mp3")
    c = world.controller()
    c.start()
    c.drop([path], "German")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    assert srt(path).read_text() == "de\n" and world.mounted == []
    assert sorted(os.listdir(world.elsewhere)) == ["far.mp3", "far.srt"]
    qtbot.waitUntil(lambda: not any((world.tmp / "data" / "copies").iterdir()), timeout=3000)


def test_unmounted_share_is_mounted(world, qtbot):
    path = world.media("mountable.mp3")
    c = world.controller()
    c.start()
    c.drop([path], "German")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    assert world.mounted == ["/media/x"]


def test_subtitles_are_rescued_when_the_folder_refuses_them(world, qtbot):
    path = world.media("far.mp3")
    srt(path).with_name("far.srt.part").mkdir()  # makes the write fail
    c = world.controller()
    c.start()
    c.drop([path], "German")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    rescued = world.tmp / "data" / "rescued" / "far.srt"
    assert rescued.read_text() == "de\n" and str(rescued) in c.queue.finished("done")[0].message


def test_existing_subtitles_are_only_replaced_when_told(world, qtbot):
    keep, replace = world.media("keep.mp3"), world.media("replace.mp3")
    srt(keep).write_text("mine"), srt(replace).write_text("mine")
    c = world.controller()
    c.start()
    c.drop([keep], "German")
    c.drop([replace], "German", overwrite=True)
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 2, timeout=8000)
    assert srt(keep).read_text() == "mine" and srt(replace).read_text() == "de\n"


def test_cancel_running_file(world, qtbot):
    path = world.media("slow.mp3", world.watched)
    c = world.controller()
    c.start()
    qtbot.waitUntil(lambda: bool(c.queue.running and c.queue.running.percent > 0), timeout=8000)
    c.cancel(c.queue.running)
    qtbot.waitUntil(lambda: names(c.queue.finished("cancelled")) == ["slow.mp3"], timeout=5000)
    assert not srt(path).exists()
    with qtbot.waitSignal(c.scanned, timeout=5000):
        c.scan_now()
    assert c.queue.waiting() == []


def test_pause_now_puts_the_file_back_and_resume_goes_on(world, qtbot):
    c = world.controller()
    c.start()
    c.drop([world.media("slow.mp3"), world.media("b.mp3")], "German")
    qtbot.waitUntil(lambda: bool(c.queue.running and c.queue.running.percent > 0), timeout=8000)
    c.pause_now()
    assert names(c.queue.waiting()) == ["slow.mp3", "b.mp3"] and not c.worker_running()
    qtbot.wait(200)
    assert c.queue.running is None and c.status()[1] == "Paused"
    c.cancel(c.queue.waiting()[0])
    c.resume()
    qtbot.waitUntil(lambda: names(c.queue.finished("done")) == ["b.mp3"], timeout=8000)


def test_idle_time_ends_the_worker(world, qtbot):
    c = world.controller(idle_ms=150)
    c.start()
    c.drop([world.media("a.mp3")], "German")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    qtbot.waitUntil(lambda: not c.worker_running(), timeout=3000)
    c.drop([world.media("b.mp3")], "German")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 2, timeout=8000)


def test_nothing_runs_while_the_old_watcher_is_on(world, qtbot):
    world.old = Legacy("t", "Ubuntu", "/x", active=True)
    world.media("w.mp3", world.watched)
    c = world.controller()
    c.start()
    c.drop([world.media("a.mp3")], "German")
    qtbot.waitUntil(lambda: c.legacy_active(), timeout=5000)
    qtbot.wait(300)
    assert names(c.queue.waiting()) == ["a.mp3"] and c.queue.running is None
    world.old = Legacy("t", "Ubuntu", "/x", active=False)
    c.check_environment()
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 2, timeout=8000)


def test_nothing_runs_until_the_environment_is_ready(world, qtbot):
    world.checks = [Check("ffmpeg", "ffmpeg", False, fix=True)]
    c = world.controller()
    c.start()
    c.drop([world.media("a.mp3")], "German")
    qtbot.waitUntil(lambda: bool(c.checks), timeout=5000)
    qtbot.wait(200)
    assert c.queue.running is None and c.status()[0] == "problem"


def test_unavailable_folder_is_shown(world, qtbot):
    world.settings.profiles[1].folders.append(str(world.tmp / "gone"))
    c = world.controller()
    with qtbot.waitSignal(c.scanned, timeout=5000):
        c.start()
    assert c.unavailable == [str(world.tmp / "gone")]


def test_quitting_mid_file_leaves_nothing_behind(world, qtbot):
    path = world.media("slow.mp3")
    c = world.controller()
    c.start()
    c.drop([path], "German")
    qtbot.waitUntil(lambda: bool(c.queue.running and c.queue.running.percent > 0), timeout=8000)
    started = time.time()
    c.shutdown()
    assert time.time() - started < 4 and not c.worker_running()
    assert os.listdir(world.elsewhere) == ["slow.mp3"]


def test_cancelling_a_file_that_just_finished_does_nothing(world, qtbot):
    world.media("a.mp3", world.watched)
    c = world.controller()
    c.start()
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    c.cancel(c.queue.finished("done")[0])
    assert c.history.entries() == [] and c.queue.finished("cancelled") == []


def test_when_every_file_crashes_the_rest_is_left_waiting(world, qtbot):
    c = world.controller()
    c.start()
    c.drop([world.media(f"crash-always {i}.mp3") for i in range(6)], "German")
    qtbot.waitUntil(lambda: c.status()[0] == "problem", timeout=12000)
    qtbot.wait(200)
    assert len(c.queue.finished("failed")) == 2 and len(c.queue.waiting()) == 4 and c.queue.running is None


def test_rescued_subtitles_are_not_made_again_at_every_scan(world, qtbot):
    path = world.media("far.mp3", world.watched)
    srt(path).with_name("far.srt.part").mkdir()
    c = world.controller()
    c.start()
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    with qtbot.waitSignal(c.scanned, timeout=5000):
        c.scan_now()
    assert c.queue.waiting() == [] and c.queue.running is None


def test_file_only_windows_can_see_is_copied(world, qtbot):
    """WSL can lose a share that Windows still has."""
    path = world.media("stale.mp3")
    c = world.controller()
    c.start()
    c.drop([path], "German")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    assert srt(path).read_text() == "de\n"


def test_a_file_that_is_gone_is_not_held_against_it(world, qtbot):
    path = world.media("gone.mp3", world.watched)
    c = world.controller()
    c.pause.pause()
    c.start()
    qtbot.waitUntil(lambda: len(c.queue.waiting()) == 1, timeout=5000)
    os.remove(path)
    c.resume()
    qtbot.waitUntil(lambda: len(c.queue.finished("failed")) == 1, timeout=8000)
    assert "can't be found" in c.queue.finished("failed")[0].message and c.history.entries() == []
    world.media("gone.mp3", world.watched)  # the share is back
    c.scan_now()
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    assert c.queue.finished("failed") == []


def started(world):
    return (world.state / "started").read_text().split()


def test_each_language_gets_its_model(world, qtbot):
    world.settings.profiles.append(Profile("Czech", "cs", [str(world.elsewhere)]))
    world.media("a.mp3", world.watched), world.media("b.mp3", world.watched), world.media("c.mp3")
    c = world.controller()
    c.start()
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 3, timeout=10000)
    assert started(world) == ["cohere", "whisperx"]
    messages = {os.path.basename(j.path): j.message for j in c.queue.finished("done")}
    assert "Cohere Transcribe" in messages["a.mp3"] and "WhisperX" in messages["c.mp3"]
    listed = [line.split("\t") for line in c.record.file.read_text(encoding="utf-8").splitlines()[1:]]
    assert [(model, language, os.path.basename(path)) for _, model, language, path in listed] == [
        ("Cohere Transcribe", "fr", "a.srt"), ("Cohere Transcribe", "fr", "b.srt"), ("WhisperX", "cs", "c.srt")]


def test_changing_the_model_restarts_the_worker(world, qtbot):
    c = world.controller()
    c.start()
    c.drop([world.media("a.mp3")], "German")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    world.settings.model = "whisperx"
    c.save_settings()
    c.drop([world.media("b.mp3")], "German")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 2, timeout=8000)
    assert started(world) == ["cohere", "whisperx"]


def test_the_environment_is_checked_again_only_when_it_matters(world, qtbot):
    c = world.controller()
    c.start()
    qtbot.waitUntil(lambda: c.status()[0] == "ready", timeout=5000)
    world.settings.profiles[1].language = "pl"
    c.save_settings()
    assert c.status()[0] == "ready" and len(world.checked) == 1
    world.settings.profiles[1].language = "cs"
    c.save_settings()
    assert c.status()[0] == "checking"
    qtbot.waitUntil(lambda: c.status()[0] == "ready", timeout=5000)
    assert [sorted(envs) for envs in world.checked] == [["cohere"], ["cohere", "whisperx"]]


def test_deleted_subtitles_are_made_again(world, qtbot):
    path = world.media("a.mp3", world.watched)
    srt(path).write_text("old")
    c = world.controller()
    c.start()
    with qtbot.waitSignal(c.scanned, timeout=5000):
        c.scan_now()
    assert c.queue.finished("done") == [] and srt(path).read_text() == "old"
    for expected in (1, 1):  # deleted before and after the app made them itself
        srt(path).unlink()
        c.scan_now()
        qtbot.waitUntil(lambda: srt(path).exists() and len(c.queue.finished("done")) == expected, timeout=8000)


class SlowScan:
    """Stands in for scan() until the test lets it finish."""

    def __init__(self, monkeypatch):
        self.seen, self.gate = [], threading.Event()
        monkeypatch.setattr(controller_module, "scan", self)

    def __call__(self, profiles):
        self.seen.append(profiles)
        self.gate.wait(5)
        return scan(profiles)


def test_a_scan_slower_than_the_interval_still_counts(world, qtbot, monkeypatch):
    world.media("a.mp3", world.watched)
    slow, c = SlowScan(monkeypatch), world.controller()
    c.start()
    qtbot.waitUntil(lambda: c.status() == ("ready", "Looking for new files…"), timeout=5000)
    c._scan_timer.timeout.emit()
    c.save_settings()  # nothing about the folders changed
    slow.gate.set()
    qtbot.waitUntil(lambda: names(c.queue.finished("done")) == ["a.mp3"], timeout=8000)
    assert len(slow.seen) == 1


def test_changed_folders_are_scanned_again(world, qtbot, monkeypatch):
    world.media("b.mp3")
    slow, c = SlowScan(monkeypatch), world.controller()
    c.start()
    qtbot.waitUntil(lambda: len(slow.seen) == 1, timeout=5000)
    world.settings.profiles[1].folders.append(str(world.elsewhere))
    c.save_settings()
    slow.gate.set()
    qtbot.waitUntil(lambda: names(c.queue.finished("done")) == ["b.mp3"], timeout=8000)
    assert len(slow.seen) == 2 and c.status() == ("ready", "Ready")
