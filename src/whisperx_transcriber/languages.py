"""The languages Whisper knows, by ISO 639-1 code."""

NAMES = {
    "af": "Afrikaans", "sq": "Albanian", "am": "Amharic", "ar": "Arabic", "hy": "Armenian",
    "as": "Assamese", "az": "Azerbaijani", "ba": "Bashkir", "eu": "Basque", "be": "Belarusian",
    "bn": "Bengali", "bs": "Bosnian", "br": "Breton", "bg": "Bulgarian", "yue": "Cantonese",
    "ca": "Catalan", "zh": "Chinese", "hr": "Croatian", "cs": "Czech", "da": "Danish",
    "nl": "Dutch", "en": "English", "et": "Estonian", "fo": "Faroese", "fi": "Finnish",
    "fr": "French", "gl": "Galician", "ka": "Georgian", "de": "German", "el": "Greek",
    "gu": "Gujarati", "ht": "Haitian Creole", "ha": "Hausa", "haw": "Hawaiian", "he": "Hebrew",
    "hi": "Hindi", "hu": "Hungarian", "is": "Icelandic", "id": "Indonesian", "it": "Italian",
    "ja": "Japanese", "jw": "Javanese", "kn": "Kannada", "kk": "Kazakh", "km": "Khmer",
    "ko": "Korean", "lo": "Lao", "la": "Latin", "lv": "Latvian", "ln": "Lingala",
    "lt": "Lithuanian", "lb": "Luxembourgish", "mk": "Macedonian", "mg": "Malagasy", "ms": "Malay",
    "ml": "Malayalam", "mt": "Maltese", "mi": "Maori", "mr": "Marathi", "mn": "Mongolian",
    "my": "Myanmar", "ne": "Nepali", "no": "Norwegian", "nn": "Nynorsk", "oc": "Occitan",
    "ps": "Pashto", "fa": "Persian", "pl": "Polish", "pt": "Portuguese", "pa": "Punjabi",
    "ro": "Romanian", "ru": "Russian", "sa": "Sanskrit", "sr": "Serbian", "sn": "Shona",
    "sd": "Sindhi", "si": "Sinhala", "sk": "Slovak", "sl": "Slovenian", "so": "Somali",
    "es": "Spanish", "su": "Sundanese", "sw": "Swahili", "sv": "Swedish", "tl": "Tagalog",
    "tg": "Tajik", "ta": "Tamil", "tt": "Tatar", "te": "Telugu", "th": "Thai", "bo": "Tibetan",
    "tr": "Turkish", "tk": "Turkmen", "uk": "Ukrainian", "ur": "Urdu", "uz": "Uzbek",
    "vi": "Vietnamese", "cy": "Welsh", "yi": "Yiddish", "yo": "Yoruba",
}

# Languages WhisperX 3.8.6 has an alignment model for. The others keep
# Whisper's own, less exact, timestamps.
ALIGNED = frozenset(
    "en fr de es it ja zh nl uk pt ar cs ru pl hu fi fa el tr da he vi ko ur te hi ca ml no nn "
    "sk sl hr ro eu gl ka lv tl sv id".split())

# The languages Cohere Transcribe 2.0 knows.
COHERE = frozenset("ar de el en es fr it ja ko nl pl pt vi zh".split())

# The three-letter codes video files use for their audio tracks.
_TAGS = {
    "af": "afr", "sq": "alb sqi", "ar": "ara", "hy": "arm hye", "eu": "baq eus", "be": "bel",
    "bn": "ben", "bs": "bos", "bg": "bul", "ca": "cat", "zh": "chi zho", "hr": "hrv",
    "cs": "cze ces", "da": "dan", "nl": "dut nld", "en": "eng", "et": "est", "fi": "fin",
    "fr": "fre fra", "gl": "glg", "ka": "geo kat", "de": "ger deu", "el": "gre ell", "he": "heb",
    "hi": "hin", "hu": "hun", "is": "ice isl", "id": "ind", "it": "ita", "ja": "jpn",
    "kk": "kaz", "ko": "kor", "la": "lat", "lv": "lav", "lt": "lit", "mk": "mac mkd",
    "ms": "may msa", "ml": "mal", "no": "nor nob", "nn": "nno", "fa": "per fas", "pl": "pol",
    "pt": "por", "ro": "rum ron", "ru": "rus", "sr": "srp", "sk": "slo slk", "sl": "slv",
    "es": "spa", "sv": "swe", "sw": "swa", "ta": "tam", "te": "tel", "th": "tha", "tl": "tgl fil",
    "tr": "tur", "uk": "ukr", "ur": "urd", "vi": "vie", "cy": "wel cym", "yue": "yue",
}


def name(code: str | None) -> str:
    return "Auto-detect" if code is None else NAMES.get(code, code)


def track_tags(code: str) -> set[str]:
    return {code, *_TAGS.get(code, "").split()}
