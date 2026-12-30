# Sottovoce: design

The app was called WhisperX Transcriber until 29 December 2026. Its Python package, its program file and its folders keep that name.

Status: approved and built. Changes made while building, and a second speech model added later, are described at the end.
Date: 2026-12-28

Items marked **(call)** were not discussed. They are proposals and can be changed.

## Intent

Today a Python script in WSL finds media files without subtitles, transcribes them with WhisperX and writes a `.srt` beside each one. A Windows scheduled task starts it at logon. Its folders and languages are written into the code, and it has no window.

Sottovoce turns this into a Windows program. Folders and languages become profiles that can be edited, and any single file can be transcribed by dropping it on the window.

## Goals

1. Everything the existing scripts do is still possible (see "Features carried over").
2. Watched folders are transcribed automatically, including new files as they arrive.
3. A file dropped on the window is transcribed, and its `.srt` is written beside the original.
4. At startup the app checks that WhisperX works in WSL, and can set it up if it doesn't.
5. Profiles hold a language and the folders it applies to.

## Non-goals

- Per-profile choice of model, prompt, line length or file naming. A profile is only a name, a language and its folders.
- Editing subtitles, translating, or labelling speakers.
- Running without an NVIDIA GPU, or on macOS or Linux.
- Installing WSL itself. If it's missing, the app says so and shows the command to run.

## What must not happen

- An existing subtitle file is overwritten without asking.
- A half-written `.srt` appears under its final name.
- The app and the old watcher use the GPU at the same time.
- One broken file stops the queue, or is retried on every scan.

## Approaches

| | Trade-off |
|---|---|
| **A. Python with Qt (chosen)** | One language for the app and the worker, and `uv` is already installed. The app is larger and starts a little slower. |
| B. C# with WPF | Small, fast and the most native. Needs the .NET SDK and a second language. |

Ruled out: a browser page, which can't see a dropped file's path; a Linux window in WSL, where drops from Explorer aren't reliable; and Electron or Tauri, which need more tooling for no gain.

The worker is one long-running process, not one process per file. Loading large-v3 takes about 20 seconds, which would otherwise be added to every file.

## How it fits together

```
Windows                                      WSL
+-----------------------------+              +---------------------------+
| App (Python, PySide6)       |  JSON lines  | Worker (Python, WhisperX) |
|  window and tray icon       | -----------> |  loads and keeps models   |
|  profiles and settings      | stdin/stdout |  transcribes one file     |
|  folder scanner, queue, log | <----------- |  writes the .srt          |
+-----------------------------+              +---------------------------+
```

**The app** decides what to transcribe and in which language. It scans folders using their Windows paths. A test walk of the current libraries (about 18,700 files) took 9 seconds from Windows.

**The worker** is given one file and one language at a time. It is adapted from `transcribe_audiobooks.py`: model loading and unloading, alignment, audio track choice, `.srt` writing. It runs from the app's own folder through `/mnt/c`, using the Python in the WhisperX environment.

### Messages

Each message is one line of JSON in UTF-8.

- App to worker: `transcribe` (id, Windows path, language or null), `cancel` (id), `unload`, `shutdown`.
- Worker to app: `ready`, `loading`, `started` (audio track), `progress` (stage, percent), `done` (subtitle count, audio length, time taken, detected language, whether aligned), `failed` (reason), `unreachable` (path), `unloaded`.

WhisperX and its libraries print to stdout, so the worker must keep the original stdout for messages and send everything else to stderr. The app writes stderr to the log. If stdin closes, the worker exits, so it can't outlive the app.

## Profiles

A profile has a name, a language (or Auto-detect) and any number of folders.

- When folders are nested, the most specific one wins. A "Mixed" profile can therefore claim one course inside a French folder.
- The same folder can't be in two profiles. The app names the profile that already has it.
- Two profiles may use the same language.
- Languages that have no alignment model still work, with less exact timing. The language list marks them. **(call)**

## Automatic transcription

These rules come from the current script and stay the same:

- Media types: mp3, m4a, m4b, flac, wav, ogg, opus, aac, mp4, mkv, webm, avi, mov, m4v.
- A file is skipped if `name.srt` or `name.<anything>.srt` is beside it.
- A file changed in the last 15 minutes is left for a later scan, because it may still be copying.
- Hidden folders, Syncthing temporary files, `metadata`, `extras`, `trailers` and `featurettes` are skipped.
- Folders are scanned every 10 minutes.
- A failed file is retried after 24 hours, or sooner if it changes. The app stores this, so it survives a restart. **(call)**
- The model leaves the GPU after 10 minutes with nothing to do.
- An unavailable folder is shown as unavailable and checked again on each scan.

## Dropped files

The Queue screen has a "Drop files or folders here" button. Clicking it opens a file picker.

- Several files, or a folder, can be dropped at once. **(call)**
- A file inside a watched folder uses that folder's profile. Anything else uses the profile selected beside the button.
- Dropped files go ahead of watched files, after the file in progress. **(call)**
- The 15-minute wait does not apply.
- If subtitles already exist, the app asks whether to replace them or skip the file. Skip is the default. **(call)**

### Reaching the file from WSL

The worker needs a Linux path to the file. In order:

1. Match the Windows path against what is mounted in WSL, from `/proc/mounts`. This covers `C:` and mounted network shares.
2. If a matching share is listed in `/etc/fstab` but not mounted, mount it as root with `wsl.exe -u root`, then use it. The current script's `sudo -n mount` can't do this on the present setup, because `sudo` asks for a password.
3. Otherwise, copy the file to a temporary folder on `C:`, transcribe the copy, write the `.srt` beside the original and delete the copy. This covers Google Drive (`G:`) and USB drives.

If the original folder can't be written to, the finished `.srt` is kept in the app's data folder and the app shows where.

## Transcribing a file

As in the current script: large-v3, float16, batch size 16, then alignment. If alignment fails, Whisper's own timestamps are used. A video with several audio tracks uses the track in the profile's language, or its default track if there is none. The `.srt` is written as `.part` and then renamed.

Two details need care:

- **Language carry-over.** WhisperX resets its language only when a file finishes. If a file fails or is cancelled, the next auto-detected file would silently use the previous language. The worker must clear `model.tokenizer` before every file. The current script has this bug.
- **Cancelling.** WhisperX calls a progress callback between batches. Raising an exception there stops the file without unloading the model.

## Environment check

This runs in the background at every start, so the window opens immediately.

| Check | Fix offered |
|---|---|
| WSL and a Linux distribution | Shows the command to run |
| `ffmpeg` | Installs it with `apt`, as root in WSL |
| `uv` | Installs it with its official installer |
| WhisperX environment | Creates it with Python 3.12 and WhisperX 3.8.6 |
| GPU visible to PyTorch | Explains what is wrong; no automatic fix |
| large-v3 model | Downloads it (about 3 GB) |

- Nothing is installed until **Set up** is clicked. Output is shown as it runs. **(call)**
- The default environment is `~/whisperx-312`, which already exists and passes. Settings can point to another one.
- An environment that exists but fails is not changed without asking.
- Transcription stays off until every check passes. Profiles can still be edited.

## Screens

```
+----------------------------------------------------------------+
| Sottovoce                   Ready, RTX 5060 Ti      [Pause v]  |
| [Queue]  [Profiles]  [Log]  [Settings]                         |
|                                                                |
|  +----------------------------------------------------------+  |
|  |                     Drag file here                       |  |
|  |                   or click to choose                     |  |
|  +----------------------------------------------------------+  |
|  Profile for dropped files: [French v]                         |
|                                                                |
|  Now      Lesson 12.mp4         German   [######----] 64%  [x] |
|  Waiting  Chapter 03.mp3        French                     [x] |
|           Chapter 04.mp3        French                     [x] |
|  Done     Chapter 02.mp3        313 subtitles      Open folder |
|  Failed   old-recording.avi     No audio track           Retry |
+----------------------------------------------------------------+
```

- **Queue:** as above, but redesigned on 2026-12-30. The running file has a panel of its own, with a caption shaped like the logo. It shows the newest two lines while the model writes them, like live subtitles on television. The worker sends them along with the progress, up to eight times a second; with WhisperX, once for each piece. (At first it played the `.srt` of the file that finished last, which felt slow: a chapter takes seconds.) The progress bar is sound that turns into words. The drop area is below the panel, then one list with Waiting, Done and Failed.
- **Themes** (2026-12-30): Black, Green, Red and Purple, chosen in Settings and used at once. Black is the default, and the logo's bars are black too. Each has a light and a dark version, and Windows decides which one is used. Ruled out: a single look, because there is nothing to choose, and a free choice of colour, because some would make text unreadable.
- **Look:** the logo's yellow is the same in every theme. Yellow is only for transcribed words and for a page's main action. Captions and headings are set in Trebuchet MS. With high contrast on, the colours are the ones chosen in Windows; with animation effects off, the sound bars stand still, but the words stay live.
- **Profiles:** list on the left; name, language and folders on the right.
- **Log:** today's log, with a button that opens the log folder.
- **Settings:** start at logon, scan interval, idle unload time, WSL distribution, environment path, and the environment check.

Closing the window leaves the app in the tray, still transcribing. The tray menu has Open, Pause and Quit. Only one copy runs; starting it again brings the window forward.

## Features carried over

| Script | App |
|---|---|
| `--watch`, `--interval` | Automatic transcription, scan interval setting |
| `--idle-unload` | Setting |
| `--dry-run` | The waiting list, which can be viewed while paused |
| `--until 08:00` | Pause menu: "Pause at a time" |
| `--limit N` | Pause menu: "Pause after N files" |
| Daily logs, kept 30 days | Same |
| Remounting a missing share | Same, now as root |
| Language override for one course | A profile with a more specific folder |

The Pause menu also has "Pause after this file". **(call)**

## First launch

If the app finds the existing script, it offers to switch over:

1. It reads the folders and languages from the script and creates the matching profiles. They are read from the script and not written into this repository, which is public.
2. It disables the "WhisperX audiobooks (watch)" task and stops the running watcher. A file in progress has no `.srt` yet, so the app picks it up again.
3. It turns on its own start at logon.

The original scripts are not changed, and the task is disabled rather than deleted, so going back is possible. If the user declines, automatic transcription stays off while the old task is enabled.

One difference: today, a new top-level folder in a library is picked up and auto-detected. In the app, only folders in a profile are watched. **(call)**

## Files and installation

- Settings: `%APPDATA%\whisperx-transcriber\settings.json`
- Logs, failure history and rescued subtitles: `%LOCALAPPDATA%\whisperx-transcriber\`
- An install script runs `uv sync` and adds a Start menu shortcut. The app opens without a console window. There is no separate installer. **(call)**

## Testing

- Automated: file selection, nested folder rules, path matching, `.srt` output, importing from the script, messages, and queue order. The app is tested with a fake worker, so these need no GPU.
- With real WhisperX: a short clip per route (`C:`, network share, `G:`), a cancelled file followed by an auto-detected one, and closing the app mid-file.
- By hand: drag and drop from Explorer, and the first-launch switch-over.

## Changes made while building

- **Freeing the GPU:** after the idle time the app ends the worker process, which also frees its memory in WSL. There are no `unload` or `shutdown` messages; the worker stops when its input closes.
- **Old watcher still on:** dropped files wait too, not only watched ones. Otherwise the two could use the GPU at the same time.
- **Share lost by WSL only:** if WSL can't find a file that Windows can see, the app uses the copy route.
- **File or drive gone:** this isn't recorded as a failure, so the file is picked up again once it is back.
- **Repeated crashes:** after four worker crashes without a success in between, transcription stops and the rest of the queue is kept.
- **Unwritable watched folder:** a file whose subtitles had to be rescued is not transcribed again until it changes.
- **Google Drive:** in mirror mode, My Drive is a normal folder on `C:` and needs no copy.

## Addition: Cohere Transcribe 2.0

Added after a trial against WhisperX large-v3 on the same recordings. Cohere made fewer mistakes in French, about as many in German and Polish, timed words more closely after a pause, kept both languages in a bilingual lesson, and was faster. It knows 14 languages.

- **Choice of model:** one setting. "Cohere" means Cohere for its 14 languages and for auto-detect, and WhisperX for the rest. "WhisperX" means WhisperX for everything. Cohere is the default.
- **Separate environments:** the two need different versions of the same libraries. Cohere's is `~/cohere-transcribe`. The check covers only the models that the current profiles need, and runs again when that changes.
- **One worker at a time:** the worker is started for one model and replaced when a file needs the other.
- **Cutting at pauses:** Cohere places words up to 19 seconds late inside long silences. The audio is therefore cut at pauses of more than a second, found by Silero VAD with a low threshold so that quiet speech isn't lost. Pieces are 4 to 34 seconds long where possible.
- **Full GPU:** if memory runs out, Cohere's batches are halved.
- **Offline:** the Cohere worker runs with `HF_HUB_OFFLINE=1` and `USE_HUB_KERNELS=NO`. Without them its libraries send Hugging Face a request for every part of the model at each start, and are soon refused.
- **Shorter subtitles, for both models:** at most two lines of 42 columns (a Chinese or Japanese character takes two) and six seconds. They end at sentence ends, pauses of 0.7 seconds and punctuation, in that order. Words that have no time of their own get one from their neighbours, so no text is lost. **(call)**
- **Which model made what:** `transcribed.txt` lists every finished file with its date, model and language, and is never pruned. **(call)**
- **Redoing files:** no screen for this. Deleting an `.srt` in a watched folder is enough.

## Left to the builder

Visual styling, module layout, exact message fields beyond those listed, and error wording.
