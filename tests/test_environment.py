import pytest

from whisperx_transcriber.environment import evaluate, fix_steps, ready, step_command
from whisperx_transcriber.models import COHERE, WHISPERX

W, C = {WHISPERX: "~/w"}, {COHERE: "~/c"}
BASE = "ffmpeg=yes\nuv=yes\n"
GOOD_W = "whisperx.env=yes\nwhisperx.version=3.8.6\nwhisperx.gpu=RTX 5060 Ti\nwhisperx.model=yes\n"
GOOD_C = "cohere.env=yes\ncohere.version=5.27.1\ncohere.gpu=RTX 5060 Ti\ncohere.model=yes\n"


def by_key(checks):
    return {c.key: c for c in checks}


@pytest.mark.parametrize("out,envs", [(GOOD_W, W), (GOOD_C, C), (GOOD_C + GOOD_W, C | W)])
def test_everything_present(out, envs):
    checks = evaluate(0, BASE + out, "", envs)
    assert ready(checks) and by_key(checks)["gpu"].detail == "RTX 5060 Ti"
    assert "uv" not in by_key(checks) and fix_steps(checks) == []
    assert len([c for c in checks if c.key == "gpu"]) == 1


def test_nothing_but_wsl():
    checks = evaluate(0, "ffmpeg=no\nuv=no\ncohere.env=no\n", "", C)
    assert not ready(checks)
    steps = fix_steps(checks)
    assert ["ffmpeg" in steps[0].title, "uv" in steps[1].title] == [True, True]
    assert [s.root for s in steps] == [True, False, False, False]
    assert "torchaudio==2.8.0" in steps[2].script and "uv venv" in steps[2].script.replace('"$uv"', "uv")
    assert "cohere-transcribe-2.0" in steps[3].script
    assert all(step_command(s, "")[-1] == "~/c" for s in steps[2:])


def test_only_the_missing_model_is_set_up():
    checks = evaluate(0, BASE + GOOD_W + "cohere.env=no\n", "", C | W)
    assert not ready(checks)
    steps = fix_steps(checks)
    assert len(steps) == 2 and all(s.env == "~/c" and "Cohere" in s.title for s in steps)


def test_environment_exists_but_is_broken():
    checks = by_key(evaluate(0, BASE + "whisperx.env=yes\nwhisperx.version=no\n", "", W))
    assert checks["package"].confirm and not checks["package"].ok
    steps = fix_steps(checks.values())
    assert "whisperx==3.8.6" in steps[0].script and " venv " not in steps[0].script


def test_no_gpu_has_no_automatic_fix():
    out = GOOD_C.replace("gpu=RTX 5060 Ti", "gpu_error=CUDA is not available")
    checks = evaluate(0, BASE + GOOD_W + out, "", C | W)
    gpu = by_key(checks)["gpu"]
    assert not gpu.ok and not gpu.fix and "CUDA is not available" in gpu.detail
    assert not ready(checks) and fix_steps(checks) == []


def test_no_wsl():
    checks = evaluate(1, "", "There is no distribution with the supplied name.", C)
    assert [c.key for c in checks] == ["wsl"] and not checks[0].ok
    assert "wsl --install" in checks[0].detail and "no distribution" in checks[0].detail


def test_a_missing_model_can_be_downloaded():
    steps = fix_steps(evaluate(0, BASE + GOOD_W.replace("model=yes", "model=no"), "", W))
    assert len(steps) == 1 and "large-v3" in steps[0].script
