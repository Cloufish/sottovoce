"""Checks that the speech models can run in WSL, and knows how to set them up.
Each model has a Python environment of its own, because their libraries need
different versions of the same packages."""

from dataclasses import dataclass

from . import wsl
from .models import COHERE, TITLES, WHISPERX

WHISPERX_VERSION = "3.8.6"
COHERE_REPO = "CohereLabs/cohere-transcribe-2.0"

# The arguments are pairs: a model's name and its environment's path.
_CHECK = r"""
if command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null; then echo ffmpeg=yes; else echo ffmpeg=no; fi
if command -v uv >/dev/null || [ -x "$HOME/.local/bin/uv" ]; then echo uv=yes; else echo uv=no; fi
look() {
name="$1"; env="${2/#\~/$HOME}"
if [ ! -e "$env" ]; then echo "$name.env=no"; return; fi
echo "$name.env=yes"
"$env/bin/python" - "$name" 2>/dev/null <<'PY' || echo "$name.version=no"
import importlib.metadata, sys
import torch
from huggingface_hub import try_to_load_from_cache
name = sys.argv[1]
if name == "whisperx":
    import faster_whisper
    package, repo = "whisperx", faster_whisper.utils._MODELS["large-v3"]
    files = ["model.bin"]
else:
    import accelerate, silero_vad, torchaudio
    import transformers.models.cohere_asr_v2
    package, repo = "transformers", "CohereLabs/cohere-transcribe-2.0"
    files = ["config.json", "processor_config.json", "tokenizer.json", "model.safetensors"]
print(f"{name}.version=" + importlib.metadata.version(package))
try:
    print(f"{name}.gpu=" + torch.cuda.get_device_name(0))
except Exception as error:
    print(f"{name}.gpu_error=" + (str(error).strip().splitlines() or [type(error).__name__])[0])
print(f"{name}.model=" + ("yes" if all(isinstance(try_to_load_from_cache(repo, f), str) for f in files) else "no"))
PY
}
while [ $# -ge 2 ]; do look "$1" "$2" & shift 2; done
wait
"""

_FFMPEG = "export DEBIAN_FRONTEND=noninteractive; apt-get update && apt-get install -y ffmpeg"
_GET_UV = ("if command -v curl >/dev/null; then curl -LsSf https://astral.sh/uv/install.sh | sh; "
           "else wget -qO- https://astral.sh/uv/install.sh | sh; fi")
_PACKAGES = {
    WHISPERX: f"whisperx=={WHISPERX_VERSION}",
    # torchaudio 2.9 drops what this version of transformers times words with.
    COHERE: "'transformers[torch,audio]==5.27.1' accelerate==1.16.0 torch==2.8.0 torchaudio==2.8.0 "
            "torchcodec==0.7.0 silero-vad==6.3",
}
_DOWNLOADS = {
    WHISPERX: "from faster_whisper.utils import download_model; download_model(\"large-v3\")",
    COHERE: f"from huggingface_hub import snapshot_download; "
            f"snapshot_download(\"{COHERE_REPO}\", ignore_patterns=[\"*.wav\"])",
}
_SIZES = {WHISPERX: "3 GB", COHERE: "4 GB"}
_UV = 'uv="$(command -v uv || echo "$HOME/.local/bin/uv")"; '
# $1 is the environment's path in every script.
_PREAMBLE = r'set -o pipefail; env="${1/#\~/$HOME}"; '


@dataclass
class Check:
    key: str
    title: str
    ok: bool
    detail: str = ""
    fix: bool = False      # Set up can put this right
    confirm: bool = False  # ask first: it changes something that exists
    model: str = ""        # the model it belongs to, if only to one
    env: str = ""          # and that model's environment


@dataclass
class Step:
    title: str
    script: str
    root: bool = False
    env: str = ""


def evaluate(code: int, out: str, err: str, envs: dict[str, str]) -> list[Check]:
    if code != 0:
        reason = (err.strip() or out.strip()).splitlines()
        return [Check("wsl", "WSL", False, "WSL or its Linux distribution isn't available. To install it, run "
                      "“wsl --install” in a terminal as administrator, then restart Windows."
                      + (f"\nWSL said: {reason[0]}" if reason else ""))]
    found = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    installed = {model: found.get(f"{model}.version", "no") != "no" for model in envs}
    checks = [Check("wsl", "WSL", True),
              Check("ffmpeg", "ffmpeg", found.get("ffmpeg") == "yes", fix=True)]
    if not all(installed.values()):
        checks.append(Check("uv", "uv", found.get("uv") == "yes", fix=True))

    errors = [found[f"{model}.gpu_error"] for model in envs if f"{model}.gpu_error" in found]
    names = [found[f"{model}.gpu"] for model in envs if f"{model}.gpu" in found]
    checks.append(Check("gpu", "NVIDIA GPU", bool(names) and not errors, (
        f"PyTorch can't use the GPU: {errors[0]}\nUpdate the NVIDIA driver in Windows, "
        "run “wsl --shutdown”, and check again.") if errors else
        names[0] if names else "Checked once the speech model is installed."))
    for model, env in envs.items():
        ok, exists, title = installed[model], found.get(f"{model}.env") == "yes", TITLES[model]
        detail = ("" if model == COHERE else found[f"{model}.version"]) if ok else \
            f"The environment exists but {title} doesn't start from it." if exists else "Not installed yet."
        checks.append(Check("package", title, ok, detail, fix=True, confirm=exists, model=model, env=env))
        downloaded = found.get(f"{model}.model") == "yes"
        checks.append(Check("model", f"{title} model", downloaded, "" if downloaded else
                            f"Not downloaded yet (about {_SIZES[model]}).", fix=True, model=model, env=env))
    return checks


def check(distro: str, envs: dict[str, str]) -> list[Check]:
    result = wsl.run([part for pair in envs.items() for part in pair], distro, script=_CHECK, timeout=180)
    return evaluate(result.code, result.out, result.err, envs)


def ready(checks) -> bool:
    return bool(checks) and all(c.ok for c in checks)


def _step(item: Check) -> Step:
    if item.key == "ffmpeg":
        return Step("Installing ffmpeg", _PREAMBLE + _FFMPEG, root=True)
    if item.key == "uv":
        return Step("Installing uv", _PREAMBLE + _GET_UV)
    title = TITLES[item.model]
    if item.key == "package":
        create = "" if item.confirm else '"$uv" venv --python 3.12 "$env" && '
        install = f'"$uv" pip install --python "$env/bin/python" {_PACKAGES[item.model]}'
        return Step(f"Installing {title} (several GB, this takes a while)", _PREAMBLE + _UV + create + install,
                    env=item.env)
    return Step(f"Downloading the {title} model", _PREAMBLE + f"\"$env/bin/python\" -c '{_DOWNLOADS[item.model]}'",
                env=item.env)


def fix_steps(checks) -> list[Step]:
    return [_step(item) for item in checks if item.fix and not item.ok]


def step_command(step: Step, distro: str) -> list[str]:
    return wsl.command(["bash", "-c", step.script, "_", step.env], distro, step.root)
