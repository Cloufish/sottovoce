import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from whisperx_transcriber.controller import Controller
from whisperx_transcriber.environment import Check
from whisperx_transcriber.profiles import Profile
from whisperx_transcriber.settings import Settings

FAKE = os.path.join(os.path.dirname(__file__), "fake_worker.py")


class World:
    """A controller with a pretend worker, environment and old watcher."""

    def __init__(self, tmp_path):
        self.tmp = tmp_path
        self.state = tmp_path / "state"
        self.watched = tmp_path / "watched"
        self.elsewhere = tmp_path / "elsewhere"
        for folder in (self.state, self.watched, self.elsewhere):
            folder.mkdir()
        self.settings = Settings(profiles=[Profile("French", "fr", [str(self.watched)]),
                                           Profile("German", "de", [])], drop_profile="German")
        self.checks = [Check("wsl", "WSL", True)]
        self.old = None
        self.mounted = []
        self.checked = []
        self.controllers = []

    def check(self, distro, envs):
        self.checked.append(envs)
        return self.checks

    def controller(self, **options):
        c = Controller(self.settings, self.tmp / "config" / "settings.json", self.tmp / "data",
                       worker_command=lambda settings, model: [sys.executable, FAKE, str(self.state), model],
                       check_environment=self.check, find_legacy=lambda: self.old,
                       mount=lambda point, distro: self.mounted.append(point) or True, **options)
        self.controllers.append(c)
        return c

    def media(self, name, folder=None, age=3600):
        path = (folder or self.elsewhere) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * 100)
        os.utime(path, (time.time() - age,) * 2)
        return str(path)


@pytest.fixture
def world(qapp, tmp_path):
    world = World(tmp_path)
    yield world
    for controller in world.controllers:
        controller.shutdown()
