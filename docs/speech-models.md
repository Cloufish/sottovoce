# Speech models

[Documentation](README.md)

Sottovoce has two speech models. Both run on your graphics card, and your files are never uploaded.

- [Which one to use](#which-one-to-use)
- [Languages](#languages)
- [Auto-detect](#auto-detect)
- [Videos with several audio tracks](#videos-with-several-audio-tracks)
- [Internet access](#internet-access)

## Which one to use

Keep the usual setting: Cohere for the languages it knows, and WhisperX for all others.

| | Cohere Transcribe 2.0 | WhisperX (large-v3) |
|---|---|---|
| Languages | 14 | 100 |
| Exact word timing | In all 14 | In 41 |
| Graphics memory | 8 GB or more | 12 GB or more |
| If graphics memory runs out | Goes on with smaller batches, which is slower | The file fails |
| Live words in the window | Several times a second | Every few sentences |
| Known weakness | Now and then leaves a stretch without capitals or punctuation | Slower to start on the first file |

In a comparison on the same recordings, Cohere made fewer mistakes in French and about as many in German and Polish. It was also faster. That was a small test, so if the result matters to you, try both.

**To compare them on a file of yours:**

1. Drop the file on the Queue page. When it is done, rename its `.srt`, for example from `Chapter 1.srt` to `Chapter 1.cohere.srt`.
2. In [Settings](settings.md#speech-model), choose **WhisperX for every language**. The first time, click **Set up** and wait.
3. Drop the file again and choose **Transcribe and replace**. The renamed subtitles stay as they are.

## Languages

**Cohere Transcribe and WhisperX, with exact timing (14):** Arabic, Chinese, Dutch, English, French, German, Greek, Italian, Japanese, Korean, Polish, Portuguese, Spanish, Vietnamese

**WhisperX only, with exact timing (27):** Basque, Catalan, Croatian, Czech, Danish, Finnish, Galician, Georgian, Hebrew, Hindi, Hungarian, Indonesian, Latvian, Malayalam, Norwegian, Nynorsk, Persian, Romanian, Russian, Slovak, Slovenian, Swedish, Tagalog, Telugu, Turkish, Ukrainian, Urdu

**WhisperX only, with less exact timing (59):** Afrikaans, Albanian, Amharic, Armenian, Assamese, Azerbaijani, Bashkir, Belarusian, Bengali, Bosnian, Breton, Bulgarian, Cantonese, Estonian, Faroese, Gujarati, Haitian Creole, Hausa, Hawaiian, Icelandic, Javanese, Kannada, Kazakh, Khmer, Lao, Latin, Lingala, Lithuanian, Luxembourgish, Macedonian, Malagasy, Malay, Maltese, Maori, Marathi, Mongolian, Myanmar, Nepali, Occitan, Pashto, Punjabi, Sanskrit, Serbian, Shona, Sindhi, Sinhala, Somali, Sundanese, Swahili, Tajik, Tamil, Tatar, Thai, Tibetan, Turkmen, Uzbek, Welsh, Yiddish, Yoruba

"Less exact timing" means that a subtitle can appear a little early or late. The words themselves aren't affected.

## Auto-detect

A profile set to **Auto-detect** leaves the language to the speech model. Which languages it can recognise depends on the [Speech model](settings.md#speech-model) setting:

- **Cohere** recognises only its 14 languages. Don't use it to auto-detect Russian or Czech, for example.
- **WhisperX** recognises all 100. It decides from the first 30 seconds and uses that language for the whole file. If a file opens with music or with an introduction in another language, choose the language yourself.

## Videos with several audio tracks

If a video has more than one audio track, the app takes the one in the profile's language. If several match, it prefers the one marked as default. If none matches, or the profile is set to Auto-detect, it takes the video's default track.

This relies on the language labels in the file. The [log](log-and-files.md#the-log-page) says which track was used, such as "audio track 2, fre".

## Internet access

Sottovoce needs the internet only for downloads:

- **Set up** downloads the programs and the models.
- **WhisperX** also downloads an extra model the first time it transcribes a language with exact timing. The size differs: the one for Polish is 2.4 GB.

After that, Cohere works offline. WhisperX looks online for its extra model again each time it starts. Without internet, its first file can stay at "Timing the words" for about five minutes before it goes on.
