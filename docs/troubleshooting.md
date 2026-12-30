# Troubleshooting

[Documentation](README.md)

- [A new file isn't picked up](#a-new-file-isnt-picked-up)
- [Transcription is off](#transcription-is-off)
- [Reasons in the Failed list](#reasons-in-the-failed-list)
- [The subtitles aren't good](#the-subtitles-arent-good)
- [Notes in the Done list](#notes-in-the-done-list)
- [Reporting a problem](#reporting-a-problem)

## A new file isn't picked up

Drop it on the Queue page. This starts it right away, and if there is something wrong with the file, a note below the drop area says what.

If you want to know why it wasn't found, check these in order:

1. **Is the app paused?** The status at the top says so.
2. **Is the file new?** The app waits until it hasn't changed for 15 minutes.
3. **Is it in the Failed list?** Files you cancelled stay there until you click **Retry**.
4. **Does it already have subtitles?** Any `name.<anything>.srt` [counts](subtitles.md#which-subtitles-count).
5. **Is it in a folder the app skips?** These are `extras`, `trailers`, `featurettes`, `metadata`, and names that start with a dot. See [which files are picked up](profiles.md#which-files-are-picked-up).
6. **Is the folder available?** On the Profiles page, it may say "(not available right now)".

## Transcription is off

A message at the top of the window says what is missing. Files keep collecting in Waiting meanwhile.

### Not ready

The message lists what is missing. Open Settings and click **Set up**. [Settings](settings.md#speech-models-in-wsl) explains each part.

### PyTorch can't use the GPU

1. Update the [NVIDIA driver](https://www.nvidia.com/drivers) in Windows. Don't install a driver inside WSL.
2. In PowerShell, run `wsl --shutdown`. This closes everything that runs in WSL.
3. In Settings, click **Check again**.

If that doesn't help, check that your graphics card is [supported](../README.md#hardware-requirements).

### The speech model keeps stopping

The speech model crashed several times in a row, so the app stopped to protect your queue. The message ends with the model's last words.

- If it mentions memory, close games and other programs that use the graphics card.
- In Settings, click **Check again**. This also starts the queue again.
- If it happens again, [report it](#reporting-a-problem).

### The settings file was damaged

The app started with the usual settings and kept the old file. The message says where. If you can't repair it, add your profiles again. Your files and subtitles aren't affected.

## Reasons in the Failed list

| Reason | What to do |
|---|---|
| No audio track in this file | The video has no sound. There is nothing to transcribe. |
| Invalid data found when processing input, or Conversion failed! | The file is damaged or incomplete. Check that it plays, or copy it again. |
| CUDA out of memory, or another message about memory | The graphics card's memory was full. Close programs that use it, and click **Retry**. This mostly happens with [WhisperX](speech-models.md#which-one-to-use). |
| The file can't be found. Its drive or network share may be offline. | Reconnect the drive. Files in watched folders are then picked up by themselves. For others, click **Retry**. |
| Could not copy the file: it needs … GB, which is more than C: has free | Make room on `C:`. For a network share, you can also [let WSL read it directly](log-and-files.md#network-shares-and-other-drives). |
| Cohere Transcribe stopped unexpectedly, WhisperX stopped unexpectedly | The model crashed twice on this file. Click **Retry**. If only this file fails, it may be damaged. |
| Cancelled | You cancelled it. Click **Retry** if you want it after all. |

## The subtitles aren't good

**They are in the wrong language, or make no sense.** The profile's language is probably wrong. Correct it on the [Profiles page](profiles.md#name-language-and-folders), then [make the subtitles again](subtitles.md#making-subtitles-again).

**They appear too early or too late.** Some languages have [less exact timing](speech-models.md#languages). If all subtitles are off by the same amount, the video itself may be the cause. Many players can shift subtitles.

**Capitals and punctuation are missing in places.** This is a known weakness of Cohere. Try [WhisperX](settings.md#speech-model) for that file.

**Quiet speech or lyrics are missing.** Speech under loud music is hard for both models. Try the other one.

## Notes in the Done list

| Note | What it means |
|---|---|
| No speech found | The model heard nobody speak. An empty `.srt` was saved. If there is speech, check the language or try the other model. |
| Less exact timing | WhisperX couldn't time each word. Either it can't do so for this language, or it couldn't download what it needs. |
| The folder can't be written to. Saved as … | The subtitles are at the path shown. Point at the row to read all of it. |
| Skipped: it already has subtitles | Subtitles appeared while the file was waiting. |

## Reporting a problem

Open an [issue on GitHub](https://github.com/Cloufish/sottovoce/issues) and say what you did, what happened, and what you expected.

It helps to add your graphics card, the speech model, the language, and the lines from the [Log page](log-and-files.md#the-log-page) around that time. If the speech model crashed, add the end of `worker-output.txt` from the log folder. Issues are public, so remove file names you don't want to share.
