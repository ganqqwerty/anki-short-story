"""Text-to-Speech API integration — supports multiple providers.

Uses urllib (stdlib) for HTTP calls. No external dependencies beyond stdlib.
Providers: OpenAI TTS, ElevenLabs, Google Gemini TTS.
"""

from __future__ import annotations

import base64
import glob
import json
import logging
import os
import struct
import time
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# HTTP header constants
# ---------------------------------------------------------------------------
_CONTENT_TYPE_JSON = "application/json"

# ---------------------------------------------------------------------------
# Hardcoded voice lists (OpenAI and Gemini have no list endpoint)
# ---------------------------------------------------------------------------

OPENAI_VOICES: list[dict[str, str]] = [
    {"id": "alloy", "name": "Alloy"},
    {"id": "ash", "name": "Ash"},
    {"id": "ballad", "name": "Ballad"},
    {"id": "cedar", "name": "Cedar"},
    {"id": "coral", "name": "Coral"},
    {"id": "echo", "name": "Echo"},
    {"id": "fable", "name": "Fable"},
    {"id": "marin", "name": "Marin"},
    {"id": "nova", "name": "Nova"},
    {"id": "onyx", "name": "Onyx"},
    {"id": "sage", "name": "Sage"},
    {"id": "shimmer", "name": "Shimmer"},
    {"id": "verse", "name": "Verse"},
]

GEMINI_VOICES: list[dict[str, str]] = [
    {"id": "Achernar", "name": "Achernar"},
    {"id": "Achird", "name": "Achird"},
    {"id": "Algenib", "name": "Algenib"},
    {"id": "Algieba", "name": "Algieba"},
    {"id": "Alnilam", "name": "Alnilam"},
    {"id": "Aoede", "name": "Aoede"},
    {"id": "Autonoe", "name": "Autonoe"},
    {"id": "Callirrhoe", "name": "Callirrhoe"},
    {"id": "Charon", "name": "Charon"},
    {"id": "Despina", "name": "Despina"},
    {"id": "Enceladus", "name": "Enceladus"},
    {"id": "Erinome", "name": "Erinome"},
    {"id": "Fenrir", "name": "Fenrir"},
    {"id": "Gacrux", "name": "Gacrux"},
    {"id": "Iapetus", "name": "Iapetus"},
    {"id": "Kore", "name": "Kore"},
    {"id": "Laomedeia", "name": "Laomedeia"},
    {"id": "Leda", "name": "Leda"},
    {"id": "Orus", "name": "Orus"},
    {"id": "Puck", "name": "Puck"},
    {"id": "Pulcherrima", "name": "Pulcherrima"},
    {"id": "Rasalgethi", "name": "Rasalgethi"},
    {"id": "Sadachbia", "name": "Sadachbia"},
    {"id": "Sadaltager", "name": "Sadaltager"},
    {"id": "Schedar", "name": "Schedar"},
    {"id": "Sulafat", "name": "Sulafat"},
    {"id": "Umbriel", "name": "Umbriel"},
    {"id": "Vindemiatrix", "name": "Vindemiatrix"},
    {"id": "Zephyr", "name": "Zephyr"},
    {"id": "Zubenelgenubi", "name": "Zubenelgenubi"},
]

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def generate_speech(text: str, tts_config: dict) -> tuple[bytes | None, str | None]:
    """Generate speech audio from text using the configured TTS provider.

    Args:
        text: The text to convert to speech.
        tts_config: Full TTS config dict (provider, per-provider sub-dicts).

    Returns:
        (audio_bytes, error_message) — audio is MP3 (OpenAI/ElevenLabs) or
        WAV (Gemini). Returns (None, error) on failure.
    """
    provider = tts_config.get("provider", "")
    if not provider:
        return None, "TTS provider not configured."

    provider_config = tts_config.get(provider, {})
    api_key = provider_config.get("api_key", "")
    if not api_key:
        return None, f"API key not configured for TTS provider '{provider}'."

    logger.info("Generating TTS: provider=%s, text_length=%d", provider, len(text))

    if provider == "openai":
        return _call_openai_tts(text, provider_config)
    elif provider == "elevenlabs":
        return _call_elevenlabs_tts(text, provider_config)
    elif provider == "gemini":
        return _call_gemini_tts(text, provider_config)
    else:
        return None, f"Unknown TTS provider: {provider}"


def list_voices(
    provider: str, provider_config: dict,
) -> tuple[list[dict[str, str]] | None, str | None]:
    """List available voices for a TTS provider.

    Args:
        provider: Provider name ("openai", "elevenlabs", "gemini").
        provider_config: Provider-specific config dict (needs api_key for ElevenLabs).

    Returns:
        (voices, error_message) — each voice has keys: id, name, description.
    """
    if provider == "openai":
        return OPENAI_VOICES, None
    elif provider == "gemini":
        return GEMINI_VOICES, None
    elif provider == "elevenlabs":
        return _list_elevenlabs_voices(provider_config)
    else:
        return None, f"Unknown TTS provider: {provider}"


def save_tts_audio(
    audio_bytes: bytes, temp_dir: str, voice_name: str, is_wav: bool = False,
) -> str:
    """Save audio bytes to a temp file.

    Args:
        audio_bytes: Raw audio data.
        temp_dir: Directory to write the file into (created if missing).
        voice_name: Voice identifier, included in filename.
        is_wav: True if audio is WAV format, False for MP3.

    Returns:
        Absolute path to the saved file.
    """
    os.makedirs(temp_dir, exist_ok=True)
    ext = "wav" if is_wav else "mp3"
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in voice_name)
    timestamp = int(time.time() * 1000)
    filename = f"tts_{timestamp}_{safe_name}.{ext}"
    path = os.path.join(temp_dir, filename)
    with open(path, "wb") as f:
        f.write(audio_bytes)
    logger.debug("save_tts_audio: saved %d bytes to %s", len(audio_bytes), path)
    return path


def cleanup_tts_files(temp_dir: str) -> None:
    """Delete all TTS temp files from the directory.

    Silently ignores missing directory or permission errors.
    """
    if not os.path.isdir(temp_dir):
        return
    pattern = os.path.join(temp_dir, "tts_*")
    for path in glob.glob(pattern):
        try:
            os.remove(path)
            logger.debug("cleanup_tts_files: removed %s", path)
        except OSError as e:
            logger.debug("cleanup_tts_files: failed to remove %s: %s", path, e)


def get_audio_mime_type(provider: str) -> str:
    """Return the MIME type for audio produced by the given provider."""
    if provider == "gemini":
        return "audio/wav"
    return "audio/mpeg"


# ---------------------------------------------------------------------------
# Provider implementations
# ---------------------------------------------------------------------------


def _call_openai_tts(
    text: str, provider_config: dict,
) -> tuple[bytes | None, str | None]:
    """Call OpenAI TTS API. Returns (mp3_bytes, None) or (None, error)."""
    api_key = provider_config.get("api_key", "")
    model = provider_config.get("model", "gpt-4o-mini-tts")
    voice = provider_config.get("voice", "alloy")

    url = "https://api.openai.com/v1/audio/speech"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": _CONTENT_TYPE_JSON,
    }
    body = {
        "model": model,
        "input": text,
        "voice": voice,
        "response_format": "mp3",
    }

    logger.debug("_call_openai_tts: model=%s, voice=%s", model, voice)

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            audio_bytes = resp.read()
            logger.debug("_call_openai_tts: received %d bytes", len(audio_bytes))
            return audio_bytes, None
    except urllib.error.HTTPError as e:
        body_text = ""
        try:
            body_text = e.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        logger.warning("_call_openai_tts: HTTP %d: %s", e.code, body_text)
        return None, f"OpenAI TTS error (HTTP {e.code})"
    except (urllib.error.URLError, TimeoutError) as e:
        logger.warning("_call_openai_tts: error %s: %s", type(e).__name__, e)
        return None, f"OpenAI TTS network error: {e}"


def _call_elevenlabs_tts(
    text: str, provider_config: dict,
) -> tuple[bytes | None, str | None]:
    """Call ElevenLabs TTS API. Returns (mp3_bytes, None) or (None, error)."""
    api_key = provider_config.get("api_key", "")
    voice_id = provider_config.get("voice_id", "")
    if not voice_id:
        return None, "ElevenLabs voice not selected."

    url = (
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        f"?output_format=mp3_44100_128"
    )
    headers = {
        "xi-api-key": api_key,
        "Content-Type": _CONTENT_TYPE_JSON,
    }
    body = {"text": text, "model_id": provider_config.get("model") or "eleven_multilingual_v2"}

    logger.debug("_call_elevenlabs_tts: voice_id=%s", voice_id)

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            audio_bytes = resp.read()
            logger.debug("_call_elevenlabs_tts: received %d bytes", len(audio_bytes))
            return audio_bytes, None
    except urllib.error.HTTPError as e:
        body_text = ""
        try:
            body_text = e.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        logger.warning("_call_elevenlabs_tts: HTTP %d: %s", e.code, body_text)
        return None, f"ElevenLabs TTS error (HTTP {e.code})"
    except (urllib.error.URLError, TimeoutError) as e:
        logger.warning("_call_elevenlabs_tts: error %s: %s", type(e).__name__, e)
        return None, f"ElevenLabs TTS network error: {e}"


def _decode_gemini_audio(data: dict) -> bytes:
    if "steps" in data:
        clips = [
            part["data"] for step in data["steps"] if step["type"] == "model_output"
            for part in step["content"] if part["type"] == "audio"
        ]
        encoded = clips[-1]
    else:
        encoded = data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
    audio = base64.b64decode(encoded, validate=True)
    if not audio:
        raise ValueError("Gemini returned empty audio")
    return audio if audio.startswith(b"RIFF") else _pcm_to_wav(audio)


def _call_gemini_tts(
    text: str, provider_config: dict,
) -> tuple[bytes | None, str | None]:
    """Call Google Gemini TTS API. Returns (wav_bytes, None) or (None, error).

    Gemini returns base64-encoded raw PCM (24kHz, 16-bit, mono).
    We convert it to WAV by prepending a RIFF header.
    """
    api_key = provider_config.get("api_key", "")
    model = provider_config.get("model") or "gemini-3.8-flash-tts"
    voice = provider_config.get("voice", "Kore")

    headers = {"Content-Type": _CONTENT_TYPE_JSON, "x-goog-api-key": api_key}
    if model.startswith("gemini-3.8-"):
        url = "https://generativelanguage.googleapis.com/v1beta/interactions"
        body: dict = {
            "model": model,
            "input": text,
            "store": False,
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]},
        }
    else:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        body = {
            "contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
            },
        }

    logger.debug("_call_gemini_tts: model=%s, voice=%s", model, voice)

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return _decode_gemini_audio(data), None
    except urllib.error.HTTPError as e:
        body_text = ""
        try:
            body_text = e.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        logger.warning("_call_gemini_tts: HTTP %d: %s", e.code, body_text)
        return None, f"Gemini TTS error (HTTP {e.code})"
    except (
        urllib.error.URLError, KeyError, IndexError,
        ValueError, TypeError, TimeoutError,
    ) as e:
        logger.warning("_call_gemini_tts: error %s: %s", type(e).__name__, e)
        return None, f"Gemini TTS error: {e}"


# ---------------------------------------------------------------------------
# Voice listing
# ---------------------------------------------------------------------------


def _list_elevenlabs_voices(
    provider_config: dict,
) -> tuple[list[dict[str, str]] | None, str | None]:
    """Fetch available voices from ElevenLabs API.

    Returns list of dicts with keys: id, name, description.
    """
    api_key = provider_config.get("api_key", "")
    if not api_key:
        return None, "ElevenLabs API key not configured."

    url = "https://api.elevenlabs.io/v2/voices?page_size=100"
    headers = {"xi-api-key": api_key}

    logger.debug("_list_elevenlabs_voices: fetching voices")

    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            voices = []
            for v in data.get("voices", []):
                labels = v.get("labels", {})
                parts = [v.get("name", "Unknown")]
                if labels.get("accent"):
                    parts.append(labels["accent"])
                if labels.get("gender"):
                    parts.append(labels["gender"])
                description = " - ".join(parts) if len(parts) > 1 else parts[0]
                voices.append({
                    "id": v.get("voice_id", ""),
                    "name": v.get("name", "Unknown"),
                    "description": description,
                })
            logger.debug("_list_elevenlabs_voices: found %d voices", len(voices))
            return voices, None
    except urllib.error.HTTPError as e:
        logger.debug("_list_elevenlabs_voices: HTTP %d", e.code)
        return None, f"ElevenLabs API error (HTTP {e.code})"
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as e:
        logger.debug("_list_elevenlabs_voices: error %s: %s", type(e).__name__, e)
        return None, f"ElevenLabs API error: {e}"


# ---------------------------------------------------------------------------
# Audio conversion
# ---------------------------------------------------------------------------


def _pcm_to_wav(
    pcm_data: bytes,
    sample_rate: int = 24000,
    channels: int = 1,
    sample_width: int = 2,
) -> bytes:
    """Convert raw PCM bytes to WAV format by prepending a RIFF/WAV header.

    Args:
        pcm_data: Raw PCM audio bytes (16-bit signed, little-endian).
        sample_rate: Samples per second (Gemini uses 24000).
        channels: Number of audio channels (1 = mono).
        sample_width: Bytes per sample (2 = 16-bit).

    Returns:
        Complete WAV file bytes (header + PCM data).
    """
    data_size = len(pcm_data)
    file_size = 36 + data_size
    byte_rate = sample_rate * channels * sample_width
    block_align = channels * sample_width

    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        file_size,
        b"WAVE",
        b"fmt ",
        16,                     # subchunk1 size (PCM)
        1,                      # audio format (1 = PCM)
        channels,
        sample_rate,
        byte_rate,
        block_align,
        sample_width * 8,       # bits per sample
        b"data",
        data_size,
    )
    return header + pcm_data
