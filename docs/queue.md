# Queue

[Documentation](README.md)

The Queue page shows what the app is doing, and is where you drop files.

- [The page at a glance](#the-page-at-a-glance)
- [The running file](#the-running-file)
- [Dropping files](#dropping-files)
- [Waiting, Done and Failed](#waiting-done-and-failed)
- [Pausing](#pausing)
- [Window and tray icon](#window-and-tray-icon)

## The page at a glance

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/queue-dark.png">
  <img src="images/queue-light.png" width="820" alt="The Queue page with ten numbered parts, which are described below">
</picture>

1. **Pages.** Queue, Profiles, Log and Settings.
2. **Status.** What the app is doing. The dot is green when all is well, red when something needs you, and grey while the app is paused or checking.
3. **Pause.** Stop now or [later](#pausing).
4. **Running file.** Its name, folder and profile. **Cancel** stops this file.
5. **Caption.** The words as they are written, and where in the file they are spoken.
6. **Progress.** Sound turns into words from left to right.
7. **Drop area.** Drop files here, or click to choose them.
8. **Profile for dropped files.** The language for files from outside your watched folders.
9. **Lists.** What is waiting, done and failed, with the number of files.
10. **Files.** Point at a row to see its full path. The last column is a button.

## The running file

Files are transcribed one at a time. The app shows these stages:

| Stage | What happens |
|---|---|
| Starting Cohere Transcribe, Starting WhisperX | The speech model's program starts in WSL. This happens for the first file, and when a file needs the other model. |
| Loading the model | The model is loaded onto the graphics card. |
| Mounting | WSL connects to a [network share](log-and-files.md#network-shares-and-other-drives). |
| Looking for the file | WSL can't find the file, so the app checks whether Windows can. |
| Copying | The file is copied to `C:` first, because WSL can't reach its drive. |
| Reading the file | The sound is taken out of the file. For a large video this can take a while. |
| Finding speech | Cohere only: silences are found, so that they can be skipped. |
| Transcribing | The words are written. |
| Timing the words | WhisperX only: a second model finds out exactly when each word is spoken. |
| Saving | The `.srt` is written. |

**The caption** shows the newest two lines. With Cohere, they change several times a second. With WhisperX, they change every few sentences. Glance at it to see whether the language is right. If it isn't, click **Cancel** and check the file's profile.

The caption is a preview. The lines in the `.srt` are [split differently](subtitles.md#how-the-text-is-split), at the ends of sentences and pauses.

## Dropping files

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/drop-dark.png">
  <img src="images/drop-light.png" width="820" alt="The drop area while files are dragged over it. It says Drop to transcribe. A note below says that Vocabulary.pdf was skipped because it isn't an audio or video file.">
</picture>

Drop files or whole folders anywhere on the Queue page. Your files are only read, never moved.

- **They go first.** Dropped files go ahead of everything from watched folders. The file that is running finishes first.
- **They start right away.** The [15-minute wait](profiles.md#which-files-are-picked-up) for new files doesn't apply.
- **Which language?** A file inside a watched folder uses that folder's profile. For any other file, the app uses the **Profile for dropped files**. Choose it before you drop. The app remembers your choice.
- **Folders.** A dropped folder stands for all the files in it and in its subfolders that have no subtitles yet.
- **Skipped files.** A note below the drop area says what was skipped and why. Point at it to see the full list.

### If a file already has subtitles

The app asks first:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/replace-dark.png">
  <img src="images/replace-light.png" width="302" alt="A question: Chapitre 05.mp3 already has subtitles. Transcribe anyway? An existing .srt with the same name as the media file is replaced. The buttons are Transcribe and replace, and Skip.">
</picture>

**Transcribe and replace** overwrites `name.srt`. Other subtitles, such as `name.en.srt`, stay as they are. The app only asks about files you drop one by one. In a dropped folder, files with subtitles are left alone.

## Waiting, Done and Failed

The last column of each list is a button. You can also press Enter on a row, or double-click it.

**Waiting** lists the files in the order they will be transcribed. **Cancel** takes a file off the list.

**Done** shows the number of subtitles, the length of the audio and the speech model. **Open folder** shows the file in Explorer. This list is cleared when you quit. The [list of transcribed files](log-and-files.md#the-list-of-transcribed-files) is kept for good.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/done-dark.png">
  <img src="images/done-light.png" width="820" alt="The Done list with the columns File, Folder and Result, and an Open folder button in each row">
</picture>

**Failed** lists files that failed, with the reason, and files that you cancelled. **Retry** puts a file at the front of the queue again. **Retry all** does that for the whole list.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/failed-dark.png">
  <img src="images/failed-light.png" width="820" alt="The Failed list with the columns File, Folder and Reason, a Retry button in each row, and a Retry all button above">
</picture>

Files in watched folders are remembered when you quit:

| The file | When the app tries it again by itself |
|---|---|
| Failed | After 24 hours, or sooner if the file changes |
| Couldn't be found, because its drive was offline | As soon as the drive is back |
| Cancelled by you | Only if the file changes |

Point at a reason that is cut off to read all of it. [Troubleshooting](troubleshooting.md) explains the common ones.

## Pausing

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/pause-dark.png">
  <img src="images/pause-light.png" width="380" alt="The Pause menu: Pause now, Pause after this file, Pause after some files, Pause at a time">
</picture>

| | The running file | The graphics card |
|---|---|---|
| **Pause now** | Stops, and starts from its beginning when you resume | Free at once |
| **Pause after this file** | Is finished | Free after the [time in Settings](settings.md#free-the-graphics-card-after) |
| **Pause after some files…** | Is finished, and counts as one of them | The same |
| **Pause at a time…** | Is finished, even if that takes longer | The same |

- To play a game or edit a video, use **Pause now**.
- The status shows what is planned, such as "Pauses at 08:00". **Cancel pause** calls it off.
- A time that has already passed today means tomorrow.
- While paused, the app still looks for new files and adds them to Waiting. Click **Resume** to go on.
- A pause isn't remembered. After you quit, the app starts working again at the next start.

## Window and tray icon

Closing the window leaves the app running in the tray, at the right end of the taskbar. Windows may hide the icon behind the **^** arrow.

- **Click** the icon to open the window. Starting the app again from the Start menu does the same.
- **Point at it** to see the status and the running file.
- **Right-click** it for **Open**, **Pause now** (or **Resume**) and **Quit**.

If you quit or shut down while a file is running, its subtitles aren't written.

- Files in watched folders that have no subtitles yet are found again at the next start.
- **All other dropped files are forgotten.** Drop them again.
