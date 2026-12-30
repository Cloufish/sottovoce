# Subtitles

[Documentation](README.md)

- [Where they are saved](#where-they-are-saved)
- [Which subtitles count](#which-subtitles-count)
- [How the text is split](#how-the-text-is-split)
- [Making subtitles again](#making-subtitles-again)
- [What the app doesn't do](#what-the-app-doesnt-do)

## Where they are saved

Beside the file, with the same name: `Chapter 1.mp3` gets `Chapter 1.srt`. The text is saved as UTF-8, so every script and accent works.

The file only appears once it is complete. Media servers and sync programs never see half of one.

- **If nobody speaks in a file,** the app writes an empty `.srt`. That way it doesn't try the same file again.
- **If the folder can't be written to,** the subtitles are saved in the [rescued folder](log-and-files.md#where-everything-is-stored). The Done list says where.

## Which subtitles count

The app doesn't transcribe a file that already has one of these beside it:

- `name.srt`
- `name.<anything>.srt`, such as `name.fr.srt` or `name.en.forced.srt`

The language doesn't matter: a French film with only `name.en.srt` is skipped too. To get French subtitles, [drop the film on the window](queue.md#if-a-file-already-has-subtitles).

> [!NOTE]
> Watch out for names with a dot after a number. `Lesson 1.2.srt` also counts as subtitles for `Lesson 1.mp3`.

Subtitles inside a video file don't count, and neither do other formats such as `.vtt` or `.ass`.

## How the text is split

The rules are the same for both speech models:

| | |
|---|---|
| Lines | At most 2 |
| Line length | At most 42 characters. A Chinese or Japanese character counts as two. |
| Time on screen | At most 6 seconds. At least 1 second, if the next subtitle leaves room. |
| Breaks | At a pause of 0.7 seconds or more, always. Otherwise at the end of a sentence, then at a comma or a short pause. |

If a silence follows, a subtitle stays up a little longer, so that there is time to read it. These rules can't be changed in the app.

## Making subtitles again

You may want this after choosing another speech model, or if the language was wrong.

- **In a watched folder:** delete the `.srt`. The app makes a new one the next time it looks. This is the easiest way for many files.
- **Anywhere:** drop the file on the Queue page and choose **Transcribe and replace**.

An `.srt` doesn't say which model made it. The [list of transcribed files](log-and-files.md#the-list-of-transcribed-files) does.

## What the app doesn't do

It doesn't translate, name the speakers, or edit subtitles. For editing, [Subtitle Edit](https://www.nikse.dk/subtitleedit) is a good free program.
