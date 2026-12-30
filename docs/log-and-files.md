# Log and files

[Documentation](README.md)

- [The Log page](#the-log-page)
- [The list of transcribed files](#the-list-of-transcribed-files)
- [Where everything is stored](#where-everything-is-stored)
- [The settings file](#the-settings-file)
- [Network shares and other drives](#network-shares-and-other-drives)
- [Uninstalling](#uninstalling)

## The Log page

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/log-dark.png">
  <img src="images/log-light.png" width="820" alt="The Log page with a line for each file that was started, saved or failed. Below are the buttons Open list of transcribed files, and Open log folder.">
</picture>

The page shows today's log: each file with its language and speech model, how long it took, and what went wrong. New lines appear as things happen.

**Open log folder** opens the logs of the last 30 days, one file per day. The folder also has `worker-output.txt`, with the raw output of the speech model since it was last started. It is useful when you report a problem.

> [!IMPORTANT]
> Logs contain the names and folders of your files. Look through them before you share them.

## The list of transcribed files

**Open list of transcribed files** opens `transcribed.txt`, which has a line for every file the app has ever transcribed:

| Date | Model | Language | Subtitles |
|---|---|---|---|
| 2026-12-30 09:13 | Cohere Transcribe | fr | `D:\Audiobooks\French\Le Tour du monde\Chapitre 01.srt` |

The columns are separated by tabs, so you can also open it in Excel. With auto-detect, WhisperX notes the language it heard. Cohere doesn't report it, so the list says "auto".

## Where everything is stored

| What | Where |
|---|---|
| Settings and profiles | `%APPDATA%\whisperx-transcriber\settings.json` |
| Logs, kept for 30 days | `%LOCALAPPDATA%\whisperx-transcriber\logs` |
| List of transcribed files | `%LOCALAPPDATA%\whisperx-transcriber\transcribed.txt` |
| Files that failed or were cancelled | `%LOCALAPPDATA%\whisperx-transcriber\history.json` |
| Subtitles that couldn't be saved beside their file | `%LOCALAPPDATA%\whisperx-transcriber\rescued` |
| Copies of files that WSL can't reach, deleted after use | `%LOCALAPPDATA%\whisperx-transcriber\copies` |
| The speech models' programs, in WSL | `~/cohere-transcribe` and `~/whisperx-312` |
| The speech models themselves, in WSL | `~/.cache/huggingface` |

To open one of the Windows folders, paste its path into Explorer's address bar. The app was called WhisperX Transcriber until December 2026, and its folders keep that name.

## The settings file

You don't need this file: everything in it can be changed in the window. It helps if you want to back up your profiles or copy them to another PC.

Quit the app before you change it, because the app overwrites it.

| Key | Usual value | In the window |
|---|---|---|
| `profiles` | none | Each has a `name`, a `language` (a code such as `"fr"`, or `null` for Auto-detect) and a list of `folders` |
| `model` | `"cohere"` | Speech model. The other value is `"whisperx"`. |
| `scan_minutes` | `10` | Look for new files every |
| `idle_minutes` | `10` | Free the graphics card after |
| `theme` | `"black"` | Theme: `"black"`, `"green"`, `"red"` or `"purple"` |
| `distro` | `""` | Linux distribution. Empty means WSL's default. |
| `cohere_env_path` | `"~/cohere-transcribe"` | Cohere environment |
| `env_path` | `"~/whisperx-312"` | WhisperX environment |
| `drop_profile` | `""` | Profile for dropped files |

The other keys are the app's own notes, and changing them has no useful effect. In particular, `start_at_logon` doesn't turn that setting on or off. Use the checkbox.

If the file is damaged, the app starts with the usual settings and keeps the old file as `settings.json.broken`.

## Network shares and other drives

Watched folders can be on any drive that Windows can see. WSL can't see all of them:

- **`C:` and other built-in drives** are read directly.
- **Network shares, Google Drive's `G:` and USB drives** are usually copied to `C:` first, one file at a time. The copy is deleted afterwards. This works by itself, but takes longer and needs enough free space on `C:`.

If you use a network share a lot, you can let WSL read it directly. This is optional.

1. Open the share once in Explorer, so that Windows is signed in to it.
2. Open WSL and make a folder for it: `sudo mkdir -p /mnt/media`
3. Add this line to `/etc/fstab`, for example with `sudo nano /etc/fstab`. Use your own server and share, and write `\040` for a space:

   ```
   \\server\media /mnt/media drvfs defaults 0 0
   ```

The app connects to the share by itself the next time it needs it. In your profiles, use the same `\\server\media` path, not a drive letter such as `Z:`.

## Uninstalling

1. In Settings, turn off **Start when I log on to Windows**.
2. Right-click the tray icon and choose **Quit**.
3. Delete the shortcut from the Start menu, and the `sottovoce` folder you cloned.
4. Delete the folders in [the table above](#where-everything-is-stored). Look inside `~/.cache/huggingface` first, because other programs may keep their models there too.

The subtitles stay beside your files.
