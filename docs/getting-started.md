# Getting started

[Documentation](README.md)

- [Before you start](#before-you-start)
- [Install the app](#install-the-app)
- [Add a profile](#add-a-profile)
- [Set up the speech model](#set-up-the-speech-model)
- [Make your first subtitles](#make-your-first-subtitles)
- [Update the app](#update-the-app)

## Before you start

You need:

- An NVIDIA graphics card with enough memory. See [hardware requirements](../README.md#hardware-requirements).
- Windows 11 with [WSL](https://learn.microsoft.com/windows/wsl/install) and a Debian-based distribution such as Ubuntu. If you don't have WSL, run `wsl --install` in a terminal as administrator and restart Windows.
- [uv](https://docs.astral.sh/uv/), which installs Python and the app's libraries: `winget install astral-sh.uv`
- About 11 GB of free disk space in WSL for one speech model.

## Install the app

In PowerShell:

```powershell
git clone https://github.com/Cloufish/sottovoce.git
cd sottovoce
powershell -ExecutionPolicy Bypass -File install.ps1
```

This installs the app for your Windows account and adds **Sottovoce** to the Start menu. Keep the `sottovoce` folder, because the app runs from it.

## Add a profile

A profile tells the app which language to expect in which folders.

1. Start **Sottovoce** and open the **Profiles** page.
2. Click **New profile** and give it a name, such as "French".
3. Choose the language.
4. Click **Add folder…** and choose a folder with audio or video in that language.

Add the profile before you set up the speech model. The app then knows which model your languages need. [Profiles](profiles.md) has the details.

## Set up the speech model

The app checks at every start whether everything it needs is there. The first time, it isn't, and a message appears at the top of the window:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/banner-dark.png">
  <img src="images/banner-light.png" width="820" alt="A message at the top of the window: Transcription is off. Not ready: ffmpeg, uv, NVIDIA GPU, Cohere Transcribe, Cohere Transcribe model. Beside it is the button Open settings.">
</picture>

1. Click **Open settings**.
2. Under **Speech models in WSL**, click **Set up**.
3. Wait. The app downloads several gigabytes and shows the progress below the button.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/setup-dark.png">
  <img src="images/setup-light.png" width="510" alt="The list of checks in Settings. WSL is ready, the other five are missing. Below are the buttons Set up and Check again.">
</picture>

Everything is installed inside WSL. When each line says **Ready**, the app starts to transcribe. [Settings](settings.md#speech-models-in-wsl) explains each line.

## Make your first subtitles

The app now goes through the folders of your profile by itself. To try a single file right away, drop it on the **Queue** page.

The words appear in the window while they are written. When the file is finished, its `.srt` is in the same folder, with the same name. Most video players load it by themselves.

Closing the window doesn't stop the app. It keeps working in the [tray](queue.md#window-and-tray-icon).

## Update the app

1. Right-click the tray icon and choose **Quit**.
2. In PowerShell, in the `sottovoce` folder:

   ```powershell
   git pull
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```

3. Start the app again.

Your profiles, settings and speech models stay as they are.
