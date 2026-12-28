"""Takes over from the earlier transcribe_audiobooks.py watcher: reads its
folders and languages, and switches off the task that starts it."""

import ast
import os
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from . import languages, wsl
from .mounts import parse_fstab, parse_mounts, to_windows
from .profiles import Profile
from .scanner import extended

TASK = "WhisperX audiobooks (watch)"
SCRIPT = "transcribe_audiobooks.py"
_NS = "{http://schemas.microsoft.com/windows/2004/02/mit/task}"


@dataclass
class Legacy:
    task: str
    distro: str
    script_dir: str
    active: bool


def parse_task(name: str, xml: str) -> Legacy | None:
    try:
        # The header claims UTF-16, but schtasks prints the console's encoding.
        root = ET.fromstring(re.sub(r"^\s*<\?xml.*?\?>", "", xml))
    except ET.ParseError:
        return None
    arguments = root.findtext(f"{_NS}Actions/{_NS}Exec/{_NS}Arguments") or ""
    script = re.search(r"(/\S+)/run\.sh", arguments)
    if "wsl.exe" not in arguments or not script:
        return None
    distro = re.search(r"\s-d\s+(\S+)", arguments)
    enabled = root.findtext(f"{_NS}Settings/{_NS}Enabled")
    return Legacy(name, distro[1] if distro else "", script[1], (enabled or "true").strip() != "false")


def find() -> Legacy | None:
    result = wsl.run_hidden(["schtasks.exe", "/query", "/xml", "/tn", TASK], timeout=20, encoding="oem")
    return parse_task(TASK, result.out) if result.code == 0 else None


def parse_script(text: str) -> tuple[dict, dict]:
    """LIBRARIES and LANGUAGE_OVERRIDES, read without running the script."""
    values = {"LIBRARIES": None, "LANGUAGE_OVERRIDES": {}}
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in values:
                values[node.targets[0].id] = ast.literal_eval(node.value)
    if values["LIBRARIES"] is None:
        raise ValueError(f"{SCRIPT} has no LIBRARIES list")
    return values["LIBRARIES"], values["LANGUAGE_OVERRIDES"]


def _find_folders(fragment: str, roots: list[str]) -> list[str]:
    """Folders whose name contains the fragment, not looking inside them."""
    found = []
    for root in roots:
        for current, folders, _ in os.walk(extended(root)):
            shown = root + current[len(extended(root)):]
            found += [os.path.join(shown, f) for f in folders if fragment in f]
            folders[:] = [f for f in folders if fragment not in f]
    return found


def build_profiles(libraries, overrides, mounts, find_folders=_find_folders) -> tuple[list[Profile], list[str]]:
    """The matching profiles, and notes about what could not be carried over."""
    by_language: dict[str | None, Profile] = {}
    notes, roots = [], []

    def add(language, folder):
        name = "Mixed" if language is None else languages.name(language)
        by_language.setdefault(language, Profile(name, language)).folders.append(folder)

    for library, folders in libraries.items():
        root = to_windows(library, mounts)
        if root is None:
            notes.append(f"{library} was left out: Windows has no path to it.")
            continue
        roots.append(root)
        for folder, language in folders.items():
            add(language, os.path.join(root, folder))
    for fragment, language in overrides.items():
        matches = find_folders(fragment, roots)
        if not matches:
            notes.append(f"No folder named “{fragment}” was found, so its language rule was left out.")
        for folder in matches:
            add(language, folder)
    return list(by_language.values()), notes


def read_profiles(old: Legacy) -> tuple[list[Profile], list[str]]:
    script = wsl.run(["cat", f"{old.script_dir}/{SCRIPT}"], old.distro)
    if script.code != 0:
        raise OSError(script.err.strip() or f"{SCRIPT} could not be read")
    mounts = parse_mounts(wsl.run(["cat", "/proc/mounts"], old.distro).out)
    mounts += [m for m in parse_fstab(wsl.run(["cat", "/etc/fstab"], old.distro).out) if m not in mounts]
    return build_profiles(*parse_script(script.out), mounts)


# Prints the watcher's process ids, after asking them to stop if $2 is "stop".
_WATCHER = r"""
for p in /proc/[0-9]*; do
  mapfile -d '' -t a < "$p/cmdline" 2>/dev/null || continue
  hit=0; watch=0
  for x in "${a[@]}"; do [ "$x" = "$1" ] && hit=1; [ "$x" = "--watch" ] && watch=1; done
  if [ $hit = 1 ] && [ $watch = 1 ]; then echo "${p#/proc/}"; [ "$2" = stop ] && kill "${p#/proc/}"; fi
done
true
"""


def switch_off(old: Legacy) -> None:
    """Disable the task, then stop the watcher. In this order, because the
    task restarts the watcher when it ends unexpectedly."""
    result = wsl.run_hidden(["schtasks.exe", "/change", "/tn", old.task, "/disable"], timeout=20, encoding="oem")
    if result.code != 0:
        raise OSError(f"The task could not be disabled: {result.err.strip()}")
    wsl.run_hidden(["schtasks.exe", "/end", "/tn", old.task], timeout=20, encoding="oem")
    script = f"{old.script_dir}/{SCRIPT}"
    wsl.run([script, "stop"], old.distro, script=_WATCHER)
    for _ in range(20):
        if not wsl.run([script, "look"], old.distro, script=_WATCHER).out.strip():
            return
        time.sleep(0.5)
    raise OSError("The task is disabled, but the old watcher is still running. Restarting Windows ends it.")
