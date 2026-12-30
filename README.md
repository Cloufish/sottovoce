<div align="center">

<img src="docs/images/logo.svg" width="120" alt="">

# Sottovoce

**Subtitles for every audiobook, course and film in your folders, made on your own graphics card.**

[Hardware](#hardware-requirements) · [Install](#install) · [Use](#use) · [Speech models](#speech-models) · [Troubleshooting](#troubleshooting) · [Documentation](docs/README.md)

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/transcribing-dark.gif">
  <img src="docs/images/transcribing-light.gif" width="820" alt="The app transcribing three audiobook files one after another. The words appear in a yellow caption while they are written, and a progress bar turns from sound into words.">
</picture>
</p>

<sub>Three of Aesop's fables from <a href="https://archive.org/details/aesop_fables_volume_one_librivox">LibriVox</a>, in real time on an RTX 5060 Ti</sub>

</div>

Sottovoce is a Windows app that writes an `.srt` beside each of your audio and video files. Point it at your folders and it keeps up with whatever you add. Or drop a file on its window.

*Sotto voce* is Italian for "in a whisper". Literally it means "under the voice", which is where subtitles go.

- **Watches folders.** New files are found and transcribed by themselves, on local drives and network shares.
- **A profile for each language.** French audiobooks in one folder, German films in another: each folder gets the right language.
- **Two speech models.** [Cohere Transcribe 2.0](https://huggingface.co/CohereLabs/cohere-transcribe-2.0) for the 14 languages it knows, [WhisperX](https://github.com/m-bain/whisperX) for 86 more.
- **Subtitles you can read.** At most two lines and six seconds, broken where a sentence or a pause ends.
- **Stays on your computer.** Only the models are downloaded. Your files aren't uploaded anywhere.
- **Gets out of the way.** It lives in the tray, and pausing it frees the graphics card at once.

## What you get

Three of the 11 subtitles the app made for [a LibriVox recording](https://archive.org/details/aesop_fables_volume_one_librivox) of Aesop's "The Fox and the Grapes", unedited:

```srt
8
00:00:28,334 --> 00:00:31,687
but it was all in vain,
for they were just out of reach.

9
00:00:31,934 --> 00:00:36,346
So he gave up trying and walked away
with an air of dignity and unconcern,

10
00:00:36,604 --> 00:00:41,428
remarking, "I thought those grapes were
ripe, but I see now they are quite sour."
```

**How long it takes.** On an RTX 5060 Ti with 16 GB, reading from a network share, over more than 1,200 files with Cohere Transcribe:

| | One hour takes about |
|---|---|
| Audiobooks (`.mp3`) | 3 minutes |
| Videos (`.mkv`), which are far larger to read | 5 minutes |

## Hardware requirements

You need an NVIDIA graphics card: a GTX 16 series, or any RTX card. AMD and Intel graphics, and the GTX 10 series and older, don't work.

How much graphics memory (VRAM) it needs depends on the [speech model](#speech-models):

| | Cohere Transcribe 2.0 | WhisperX (large-v3) |
|---|---|---|
| Graphics card | **8 GB** of VRAM or more | **12 GB** of VRAM or more |
| VRAM used while transcribing | About 6 GB, or up to 9.5 GB if the card has it free | About 10.5 GB |
| Disk space in WSL | 11 GB | 10 GB, plus a model for each language that gets exact word timing (2.4 GB for Polish) |

Only one speech model is loaded at a time, so using both takes no more VRAM than WhisperX alone. You also need 16 GB of RAM.

The app has only been tested on an RTX 5060 Ti with 16 GB of VRAM, in a PC with 32 GB of RAM. The smaller sizes above are estimates from what it used there.

**If VRAM is short,** close games and other programs that use the graphics card. Cohere Transcribe also switches to smaller batches by itself, which is slower. WhisperX doesn't, so the file ends up in the **Failed** list.

## Install

You need:

- Windows 11 with [WSL](https://learn.microsoft.com/windows/wsl/install) and a Debian-based distribution such as Ubuntu
- A PC that meets the [hardware requirements](#hardware-requirements)
- [uv](https://docs.astral.sh/uv/): `winget install astral-sh.uv`

Then, in PowerShell:

```powershell
git clone https://github.com/Cloufish/sottovoce.git
cd sottovoce
powershell -ExecutionPolicy Bypass -File install.ps1
```

1. Start **Sottovoce** from the Start menu.
2. On the **Profiles** page, add a language and its folders.
3. If the app says something isn't ready, open **Settings** and click **Set up**. It installs what your profiles need inside WSL, which takes a while the first time.

Keep the `sottovoce` folder: the app runs from it.

**To update,** quit the app from its tray icon, run `git pull`, and run `install.ps1` again.

## Use

This is the short version. The [documentation](docs/README.md) describes every feature and setting, with screenshots.

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/profiles-dark.png">
  <img src="docs/images/profiles-light.png" width="820" alt="The Profiles page: a list of profiles, and the name, language and watched folders of the French one">
</picture>
</p>

**Profiles.** A profile is a language and the folders it applies to. If one folder is inside another, the inner folder's profile is used. Choose Auto-detect for folders with mixed languages. In a video with several audio tracks, the track in the profile's language is used.

**Watched folders.** The app looks for new files every 10 minutes, which you can change in Settings. It skips files that already have subtitles (`name.srt` or `name.fr.srt`).

**Dropped files.** Drop files or whole folders on the window. They go ahead of everything else that is waiting. A file inside a watched folder uses that folder's profile; for anything else, choose the profile beside the drop area. The app asks before it replaces subtitles.

**Transcribing something again.** Delete the `.srt` of a file in a watched folder, and the app makes a new one the next time it looks. For any other file, drop it on the window.

**Themes.** In Settings, choose Black, Green, Red or Purple. Each has a light and a dark version, and the window uses the one Windows is set to.

**Reading along.** The words appear in the window while they are written, so you can see at a glance whether the language is right. With WhisperX, they come a few sentences at a time.

**Pausing.** Pause now, after the current file, after a number of files, or at a set time. "Pause now" also frees the graphics card. If you quit or shut down, the waiting files in watched folders are picked up again at the next start. Files you dropped from elsewhere have to be dropped again.

Closing the window leaves the app running in the tray. To quit, right-click the tray icon. In Settings, you can have it start with Windows.

<details>
<summary>File types</summary>

- Audio: `.mp3` `.m4a` `.m4b` `.flac` `.wav` `.ogg` `.opus` `.aac`
- Video: `.mp4` `.mkv` `.webm` `.avi` `.mov` `.m4v`

</details>

## Speech models

| | Cohere Transcribe 2.0 | WhisperX (large-v3) |
|---|---|---|
| Used for | The languages it knows, unless you choose otherwise | All other languages, or every language if you prefer it |
| Languages | Arabic, Chinese, Dutch, English, French, German, Greek, Italian, Japanese, Korean, Polish, Portuguese, Spanish, Vietnamese | 100, of which 41 get exact word timing |
| Auto-detect | Only among those 14 | Among all of them |
| Known weakness | Now and then leaves a stretch without capitals or punctuation | Slower to start on the first file |

Choose the model in **Settings**. You only need to install the ones your profiles use.

An `.srt` doesn't say which model made it, but the app keeps a list: **Log**, then **Open list of transcribed files**.

## Troubleshooting

**A new file isn't picked up.** The app waits until a file hasn't changed for 15 minutes, in case it is still copying. Drop it on the window to start right away. It also skips folders named `extras`, `trailers`, `featurettes` or `metadata`, and names that start with a dot.

**"PyTorch can't use the GPU".** Update the NVIDIA driver in Windows, run `wsl --shutdown`, and click **Check again** in Settings.

**The folder can't be written to.** The subtitles aren't lost. They are saved in the `rescued` folder listed below, and the **Done** list says where.

**Something else went wrong.** The **Failed** list gives the reason and a **Retry** button. The **Log** page has the details.

## Where things are kept

| What | Where |
|---|---|
| Settings and profiles | `%APPDATA%\whisperx-transcriber\settings.json` |
| Logs, kept for 30 days | `%LOCALAPPDATA%\whisperx-transcriber\logs` |
| List of transcribed files, with date and speech model | `%LOCALAPPDATA%\whisperx-transcriber\transcribed.txt` |
| Subtitles that couldn't be saved beside their file | `%LOCALAPPDATA%\whisperx-transcriber\rescued` |
| The speech models' programs, in WSL | `~/cohere-transcribe` and `~/whisperx-312` |
| The speech models themselves, in WSL | `~/.cache/huggingface` |

The app was called WhisperX Transcriber until December 2026, and its folders keep that name.

**To uninstall,** turn off "Start when I log on to Windows" in Settings and quit the app from its tray icon. Then delete its Start menu shortcut, the `sottovoce` folder you cloned, and the places in the table. Other programs may share `~/.cache/huggingface`, so look inside before you delete it.

## How it works

```mermaid
flowchart LR
    folders[Watched folders] --> queue
    drop[Dropped files] --> queue
    subgraph windows [Windows]
        queue[Queue, window and tray icon]
    end
    subgraph wsl [WSL]
        worker[Worker with one speech model]
    end
    queue -- one file at a time --> worker
    worker -- progress --> queue
    worker --> srt[.srt beside the file]
```

The app is Python and Qt. It starts a worker inside WSL and talks to it in lines of JSON. Only one speech model is loaded at a time, and it is unloaded after 10 minutes without work. The full design is in [docs/superpowers/specs](docs/superpowers/specs/).

## Development

```powershell
uv sync
uv run pytest
```

The tests use a stand-in for the speech models, so they need neither WSL nor a graphics card.

`uv run python tools/make_logo.py` draws the logo and the app's icon again.

## Thanks

To the people behind [WhisperX](https://github.com/m-bain/whisperX), [Whisper](https://github.com/openai/whisper), [Cohere Transcribe](https://huggingface.co/CohereLabs/cohere-transcribe-2.0), [Silero VAD](https://github.com/snakers4/silero-vad) and [Qt for Python](https://doc.qt.io/qtforpython-6/), which do the hard parts. This is an independent project, not connected with any of them.
