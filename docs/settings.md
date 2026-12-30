# Settings

[Documentation](README.md)

Changes are saved at once. There is no Save button.

| Setting | Usual value |
|---|---|
| [Speech model](#speech-model) | Cohere Transcribe 2.0, and WhisperX for languages it doesn't know |
| [Look for new files every](#look-for-new-files-every) | 10 minutes |
| [Free the graphics card after](#free-the-graphics-card-after) | 10 minutes |
| [Theme](#theme) | Black |
| [Start when I log on to Windows](#start-when-i-log-on-to-windows-in-the-tray) | Off |
| [Linux distribution](#linux-distribution) | WSL's default |
| [Cohere environment](#cohere-environment-and-whisperx-environment) | `~/cohere-transcribe` |
| [WhisperX environment](#cohere-environment-and-whisperx-environment) | `~/whisperx-312` |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/settings-dark.png">
  <img src="images/settings-light.png" width="760" alt="The Settings page with its three parts: Transcribing, App, and Speech models in WSL">
</picture>

## Transcribing

### Speech model

- **Cohere Transcribe 2.0, and WhisperX for languages it doesn't know.** Cohere is used for its 14 languages and for auto-detect.
- **WhisperX for every language.** Choose this if you like its results better, or if auto-detect should recognise more than Cohere's 14 languages.

The change applies from the next file on. Files that already have subtitles aren't transcribed again. If the model you choose isn't installed yet, transcription stops until you click [Set up](#speech-models-in-wsl).

[Speech models](speech-models.md) compares the two.

### Look for new files every

How often the app looks for new files in your watched folders, from 1 minute to 1440 (a day).

A shorter time finds new files sooner, but each one still has to be [unchanged for 15 minutes](profiles.md#which-files-are-picked-up). Choose a longer time if looking through a large network share takes long or wakes up its disks.

### Free the graphics card after

How long the speech model stays loaded when there is nothing to do, from 1 minute to 1440 (a day).

While it is loaded, it takes up [several gigabytes](../README.md#hardware-requirements) of the graphics card's memory, and the next file starts faster. Choose a short time if you often use the card for other things. To free it at once, use [Pause now](queue.md#pausing).

## App

### Theme

Black, Green, Red or Purple. Each has a light and a dark version, and the app uses the one Windows is set to.

<img src="images/themes.png" width="820" alt="The four themes from top to bottom: Black, Green, Red and Purple. The light version is on the left, the dark version on the right.">

Two Windows settings also change the look:

- With a **contrast theme**, the app uses the colours of that theme and ignores this setting.
- With **animation effects** off, the sound bars stand still. The words in the caption still appear live.

### Start when I log on to Windows, in the tray

The app starts with Windows, without opening its window. Turn this on if you want your folders to be kept up to date without thinking about it.

## Speech models in WSL

The speech models run in WSL, the Linux that is built into Windows. This list shows whether everything they need is there. The app checks at every start, and lists only the models that your profiles need.

| Line | What it is | If it says Missing |
|---|---|---|
| **WSL** | Linux in Windows | Run `wsl --install` in a terminal as administrator, then restart Windows. |
| **ffmpeg** | Reads the sound from your files | **Set up** installs it. |
| **uv** | Installs the speech models' programs. Listed only when it is needed. | **Set up** installs it. |
| **NVIDIA GPU** | Your graphics card | It can only be checked once a speech model is installed. If it is still missing then, see [Troubleshooting](troubleshooting.md#pytorch-cant-use-the-gpu). |
| **Cohere Transcribe**, **WhisperX** | The program that runs the model | **Set up** installs it. |
| **Cohere Transcribe model**, **WhisperX model** | The model itself | **Set up** downloads it: about 4 GB for Cohere, 3 GB for WhisperX. |

**Set up** installs everything that is missing and shows its output below. Nothing is installed before you click it. You can keep using the window meanwhile, but don't quit the app, or the setup stops. If a step fails, the last lines say why. Click **Set up** again to go on from there.

**Check again** repeats the check, for example after you updated a driver.

If an environment already exists but doesn't work, the app asks before it changes anything in it.

### Linux distribution

Which Linux to use, if you have more than one in WSL. "WSL's default" is the one that opens when you type `wsl`. The distribution must be based on Debian, such as Ubuntu, because the setup uses `apt`.

After a change, the app checks again. The new distribution needs its own setup.

### Cohere environment and WhisperX environment

The folders in WSL where the speech models' programs are installed. `~` is your home folder there. The two are separate because they need different versions of the same libraries.

Change a path only if you already have a working environment somewhere else, or want one in another place. If you clear the field, the usual path comes back.
