"""Reads a chat answer aloud with a Gemini voice, so it sounds the same on every device."""
from __future__ import annotations

import hashlib
import io
import re
import wave
from functools import lru_cache

from agri import cache
from agri.config import get_settings

VOICE = "Kore"
SPEECH_TTL_S = 24 * 3600
SAMPLE_RATE = 24_000  # what Gemini returns when it sends bare samples


def plain(markdown: str) -> str:
    """Markdown marks and table pipes would be read out as words."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", markdown)
    text = re.sub(r"(?m)^\s*\|?[\s|:-]*-{3,}[\s|:-]*$", " ", text)
    return re.sub(r"[*_`#>|]", " ", text)


def as_wav(audio: bytes) -> bytes:
    if audio.startswith(b"RIFF"):
        return audio
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SAMPLE_RATE)
        f.writeframes(audio)
    return buf.getvalue()


@lru_cache(maxsize=32)  # replaying an answer costs no quota
def synthesize(text: str) -> bytes:
    settings = get_settings()
    key = "tts:" + hashlib.sha256(f"{settings.gemini_tts_model}|{VOICE}|{text}".encode()).hexdigest()
    shared = cache.get(key)
    if shared is not None:
        return shared
    audio = _synthesize(text)
    cache.put(key, audio, SPEECH_TTL_S)
    return audio


def _synthesize(text: str) -> bytes:
    from google import genai
    from google.genai import types

    settings = get_settings()
    client = genai.Client(api_key=settings.google_api_key)
    response = client.models.generate_content(
        model=settings.gemini_tts_model,
        contents=plain(text),
        config=types.GenerateContentConfig(response_modalities=["AUDIO"], speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=VOICE)))),
    )
    return as_wav(response.candidates[0].content.parts[0].inline_data.data)
