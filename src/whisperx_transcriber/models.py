"""Which speech model transcribes what."""

from . import languages

COHERE, WHISPERX = "cohere", "whisperx"
TITLES = {COHERE: "Cohere Transcribe", WHISPERX: "WhisperX"}


def model_for(language: str | None, preferred: str) -> str:
    """The preferred model, or WhisperX for a language Cohere doesn't know."""
    if preferred == COHERE and (language is None or language in languages.COHERE):
        return COHERE
    return WHISPERX


def needed(settings) -> dict[str, str]:
    """The models the profiles call for, with the path of each one's
    environment in WSL."""
    wanted = {model_for(p.language, settings.model) for p in settings.profiles} or {settings.model}
    paths = {COHERE: settings.cohere_env_path, WHISPERX: settings.env_path}
    return {model: path for model, path in paths.items() if model in wanted}
