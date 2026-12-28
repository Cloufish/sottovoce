# WhisperX Transcriber Implementation Plan

> **For agentic workers:** use superpowers:executing-plans to implement this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Windows tray app that transcribes watched folders and dropped files with WhisperX in WSL, using profiles of language plus folders.

**Architecture:** A PySide6 app on Windows owns settings, scanning, the queue and the window. It starts one worker process inside WSL through `wsl.exe` and exchanges JSON lines with it over stdin and stdout. The worker holds the WhisperX models and writes the `.srt` files.

**Tech stack:** Python 3.13 and PySide6-Essentials on Windows, managed by `uv`. Python 3.12 and WhisperX 3.8.6 in WSL. Tests use pytest and pytest-qt.

**Spec:** `docs/superpowers/specs/2026-12-28-whisperx-transcriber-design.md`

## Global constraints

- Model `large-v3`, device `cuda`, compute type `float16`, batch size 16.
- Scan every 600 s. Leave the GPU after 600 s idle. Skip files changed in the last 900 s. Retry failures after 24 h or when the file changes.
- Logs: one file per day, kept 30 days.
- Settings in `%APPDATA%\whisperx-transcriber\settings.json`; everything else in `%LOCALAPPDATA%\whisperx-transcriber\`.
- Never overwrite a `.srt` unless the job says so. Always write `<name>.srt.part`, then rename.
- `worker/` may import only the standard library, WhisperX and its dependencies, and must run on Python 3.12.
- The repository is public: no real NAS address, share name or user name in code, tests or docs.
- The original scripts are never modified. The scheduled task is only disabled, and only after a click.
- No commits: the user hasn't asked for any.

## One change from the spec

After the idle time the app ends the worker process instead of sending `unload`. This frees the GPU and also the worker's memory in WSL, and needs one mechanism fewer. `unload` and `unloaded` are therefore not implemented.

## Review focus

1. **Names with accents, apostrophes, `#`, `%` or emoji, and paths over 260 characters:** transcribed like any other file. (Tasks 1, 2)
2. **The worker dies mid-file (WSL shut down, driver crash):** the file is tried once more, then marked failed, and the queue moves on. No endless restarts. (Task 5)
3. **A share disappears during a scan:** its folder is shown as unavailable, and nothing crashes. (Task 1)
4. **A damaged settings file:** it is kept as `settings.json.broken`, the app starts with defaults and says so. (Task 1)
5. **A drop that isn't a local media file (a browser link, a text file):** the app says it was skipped and why. (Task 6)

## Files

```
pyproject.toml, install.ps1, README.md, .gitignore
src/whisperx_transcriber/
  __main__.py       entry point, single instance, --minimized
  languages.py      language names, 639-2 tags, which have alignment models
  profiles.py       Profile, folder rules
  settings.py       Settings, load and save
  scanner.py        finds media without subtitles
  history.py        failed and cancelled files, kept across restarts
  jobqueue.py       Job, JobQueue, PauseRule
  mounts.py         Windows path <-> WSL path (used on both sides)
  wsl.py            runs commands in WSL
  environment.py    checks and fixes
  legacy.py         reads and switches off the old watcher
  logs.py           daily log
  worker_client.py  QProcess around the worker
  controller.py     ties scanning, queue, worker and environment together
  ui/               main_window, queue_page, profiles_page, log_page, settings_page
  worker/           main (message loop), engine (WhisperX), srt
tests/              one file per module, plus fake_worker.py
```

---

### Task 1: Profiles, settings, scanning and history

**Files:** create `pyproject.toml`, `.gitignore`, `languages.py`, `profiles.py`, `settings.py`, `scanner.py`, `history.py`; tests `test_profiles.py`, `test_settings.py`, `test_scanner.py`, `test_history.py`.

**Produces:**
- `Profile(name: str, language: str | None, folders: list[str])`
- `path_key(path: str) -> str`: normalised and case-folded, for comparing Windows paths
- `profile_for(path, profiles) -> Profile | None`: the most specific folder wins
- `owner_of_folder(folder, profiles) -> Profile | None`: exact folder match
- `Settings(profiles, scan_minutes=10, idle_minutes=10, distro="", env_path="~/whisperx-312", start_at_logon=False, drop_profile="", legacy_declined=False)` with `load(path) -> tuple[Settings, str | None]` (second value is a warning) and `save(path)`
- `Found(path: str, profile: str, language: str | None, mtime: float)`
- `scan(profiles, now=None, min_age=900) -> ScanResult(files: list[Found], unavailable: list[str])`
- `subtitles_beside(path) -> list[str]`, `is_media(path) -> bool`, `extended(path) -> str` (adds the `\\?\` prefix)
- `History(path)` with `record(path, mtime, kind, reason, now)`, `allows(path, mtime, now) -> bool`, `forget(path)`, `entries()`; `kind` is `"failed"` or `"cancelled"`

Steps:
- [x] Write tests: nested folder wins; `C:\French2` is not inside `C:\French`; comparison ignores case and slash direction; settings round trip; damaged file moved to `.broken` with a warning; `name.srt` and `name.fr.srt` both count as subtitles while `name2.srt` does not; fresh files skipped; skip folders skipped; a nested folder is scanned once with its own profile; missing folder reported as unavailable; names from review focus 1 and a path over 260 characters are found; a failed file is allowed after 24 h or when changed; a cancelled one only when changed.
- [x] Run `uv run pytest`; expect import errors.
- [x] Implement, then run again; expect all to pass.

### Task 2: Paths between Windows and WSL

**Files:** create `mounts.py`; test `test_mounts.py`.

**Produces:**
- `Mount(source: str, point: str)`: source is a Windows path such as `C:\` or `\\nas\media`
- `parse_mounts(text) -> list[Mount]` and `parse_fstab(text) -> list[Mount]`: Windows drives and shares only
- `to_linux(path, mounts) -> str | None`, `to_windows(path, mounts) -> str | None`

Steps:
- [x] Write tests using lines in the real `/proc/mounts` format (`\134` escapes): drive, share, longest match, `\\nas\media2` not matching `\\nas\media`, spaces as `\040`, a share at `\\100.64.0.1\x` in fstab not decoded as an octal escape, unknown drive gives `None`, round trip.
- [x] Implement; expect all to pass.

### Task 3: Worker

**Files:** create `worker/srt.py`, `worker/engine.py`, `worker/main.py`; tests `test_srt.py`, `test_worker.py`.

**Consumes:** `mounts`, `languages`.

**Produces:**
- `to_srt(segments) -> str`, `write_srt(path, text)`
- `Engine.transcribe(path, language, report) -> dict`, where `report(kind, **fields)` sends an event and raises `Cancelled` after a cancel
- `serve(lines, send, engine, resolve) -> None`: the message loop
- Commands: `{"cmd":"transcribe","id","path","language","overwrite"}`, `{"cmd":"cancel","id"}`, `{"cmd":"shutdown"}`
- Events: `ready`, `loading`, `started` (`track`, `track_language`), `progress` (`stage`, `percent`), `done` (`subtitles`, `seconds`, `took`, `language`, `aligned`), `failed` (`reason`), `cancelled`, `skipped`, `unreachable` (`mount_point`). All but `ready` carry `id`.

Steps:
- [x] Write tests with a fake engine: events in order; an engine error gives `failed` and the loop continues; cancel stops the running file; an existing `.srt` without `overwrite` gives `skipped`; end of input stops the loop; an unmapped path gives `unreachable`, with the mount point if fstab has it; a malformed line is ignored. Engine tests with a stand-in model: the tokenizer is cleared before every file; alignment failure falls back; the preferred audio track is chosen.
- [x] Implement. `main` duplicates file descriptor 1 for messages, then points 1 at 2, before importing WhisperX.
- [x] Transcribe a real clip through `wsl.exe` and check the `.srt`.

### Task 4: Queue

**Files:** create `jobqueue.py`; test `test_jobqueue.py`.

**Produces:**
- `Job(id, path, profile, language, source, overwrite=False, status="waiting", ...)`; `source` is `"dropped"` or `"watched"`; `status` is `waiting`, `running`, `done`, `failed` or `cancelled`
- `JobQueue`: `add_dropped(path, profile, language, overwrite) -> Job | None`, `sync_watched(found: list[Found])`, `next() -> Job | None`, `finish(job, status, message="")`, `requeue(job)`, `cancel(job)`, `retry(job)`, `running`, `waiting()`, `finished(status)`
- `PauseRule`: `pause()`, `after_current()`, `at(datetime)`, `after(n)`, `resume()`, `file_finished()`, `blocks(now) -> bool`, `describe() -> str`

Steps:
- [x] Write tests: dropped before watched; dropping a waiting watched file moves it ahead; dropping the running file returns `None`; a sync adds new files, removes vanished ones and never touches dropped or finished jobs; `requeue` puts a job first; each pause rule.
- [x] Implement; expect all to pass.

### Task 5: Worker client, environment, old watcher and controller

**Files:** create `wsl.py`, `environment.py`, `legacy.py`, `logs.py`, `worker_client.py`, `controller.py`; tests `test_environment.py`, `test_legacy.py`, `test_logs.py`, `test_controller.py`, `fake_worker.py`.

**Produces:**
- `wsl.run(args, distro="", script=None, root=False, timeout=...) -> Result(code, out, err)`
- `environment.check(settings) -> list[Check(key, title, ok, detail, fix)]`, `environment.fix_steps(checks, settings) -> list[Step]`
- `legacy.find() -> Legacy | None` (`task`, `script_dir`, `distro`, `active`), `legacy.read_profiles(legacy) -> list[Profile]`, `legacy.switch_off(legacy)`
- `Controller(QObject)` with signals `changed`, `environment_changed`, `message(str)`; methods `start()`, `scan_now()`, `drop(paths, profile, overwrite)`, `cancel(job)`, `retry(job)`, `pause_now()`, `resume()`, `shutdown()`

Rules:
- Nothing is dispatched while a check fails, a pause applies, or the old watcher's task is enabled.
- `unreachable` with a mount point: mount as root and send again. Without one, or if that fails: copy to `%LOCALAPPDATA%\whisperx-transcriber\temp`, transcribe, put the `.srt` beside the original, delete the copy. If that write fails, keep the `.srt` in `rescued\`.
- If the worker dies during a file, the file is tried once more and then fails. Three deaths in a row before `ready` stop the worker, with the last error shown.
- `switch_off` disables the task before stopping it, because the task restarts itself on failure.

Steps:
- [x] Write tests with the fake worker: a file completes; crash once then succeed; crash twice then fail and continue; copy route puts the `.srt` beside the original and removes the copy; unwritable original goes to `rescued`; pause now returns the running file to the front; idle time ends the worker; an active old watcher blocks dispatch. Legacy tests: folders, languages and overrides read from a sample script; task XML with and without `<Enabled>false</Enabled>`.
- [x] Implement; expect all to pass.

### Task 6: Window and tray

**Files:** create `ui/*`, `__main__.py`; test `test_ui.py`.

Steps:
- [x] Write tests: dropping a media file queues it with the chosen profile; a file in a watched folder uses that folder's profile; a web link and a text file are reported as skipped; existing subtitles prompt, with Skip as default; adding a folder owned by another profile is refused and names the profile; closing the window hides it.
- [x] Implement the four pages from the spec, the tray menu, first-launch switch-over and environment setup.
- [x] Render each page to an image and look at it, in light and dark.

### Task 7: Install and verify for real

**Files:** create `install.ps1`, `README.md`; update the spec for the one change above.

Steps:
- [x] `install.ps1` runs `uv sync` and creates the Start menu shortcut to `.venv\Scripts\whisperx-transcriber.exe`.
- [x] With real WhisperX: files on `C:`, on a network share and on `G:`; cancel, then an auto-detected file; close the app mid-file and confirm no process is left in WSL.
- [x] Read the old watcher's profiles for real, without switching it off. The user makes that switch.
