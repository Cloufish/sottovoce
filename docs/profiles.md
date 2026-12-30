# Profiles

[Documentation](README.md)

A profile is a language and the folders it applies to. Make one for each language you have.

- [Name, language and folders](#name-language-and-folders)
- [Folders inside folders](#folders-inside-folders)
- [Which files are picked up](#which-files-are-picked-up)
- [Folders that are offline](#folders-that-are-offline)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/profiles-dark.png">
  <img src="images/profiles-light.png" width="820" alt="The Profiles page. On the left are three profiles: French, German and Language courses. On the right are the name, language and watched folders of the French one.">
</picture>

## Name, language and folders

**New profile** adds one, and **Delete profile** removes the selected one. Deleting a profile never touches the files in its folders. Every change is saved at once.

**Name.** Anything you like. Two profiles can't have the same name.

**Language.** The language spoken in the files. This matters: with the wrong language, the subtitles are useless.

- Below the list you can see which [speech model](speech-models.md) the profile uses.
- "Less exact timing" after a language means that its subtitles can appear a little early or late.
- **Auto-detect** lets the speech model decide for each file. Use it for folders with mixed languages. If you know the language, choose it.

**Watched folders.** The app transcribes everything in these folders and their subfolders, and keeps looking for new files. A profile can have any number of folders, on local drives and network shares. It can also have none. You can then still choose it for [files you drop](queue.md#dropping-files).

A folder can belong to only one profile. If you change a profile's language, watched files that are still waiting get the new one. Files you dropped keep the old one.

## Folders inside folders

If one watched folder is inside another, the inner folder's profile is used there. So you can make an exception for one folder:

| Profile | Folder |
|---|---|
| French | `D:\Audiobooks` |
| German | `D:\Audiobooks\German` |

Everything in `D:\Audiobooks` is transcribed as French, except what is in `D:\Audiobooks\German`.

## Which files are picked up

The app looks at the start, after every change to a profile, and then every 10 minutes. You can [change that](settings.md#look-for-new-files-every).

**File types**

- Audio: `.mp3` `.m4a` `.m4b` `.flac` `.wav` `.ogg` `.opus` `.aac`
- Video: `.mp4` `.mkv` `.webm` `.avi` `.mov` `.m4v`

**Skipped**

- Files that [already have subtitles](subtitles.md#which-subtitles-count)
- Files that changed in the last 15 minutes, because they may still be copying. They are picked up later. To start right away, drop the file on the Queue page.
- Files whose name starts with a dot or with `~syncthing~`
- Folders named `extras`, `trailers`, `featurettes` or `metadata`, folders whose name starts with a dot, and links to other folders
- Files that failed in the last 24 hours, or that you cancelled

## Folders that are offline

If a drive is unplugged or a network share is down, the folder is marked "(not available right now)". The app looks again at every scan and goes on when the folder is back. You don't need to do anything.
