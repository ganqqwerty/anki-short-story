"""Tests for tts.py — TTS API integration and utilities.

These tests run outside Anki via mocks in conftest.py.
"""

from __future__ import annotations

import json
import os
import struct
from unittest.mock import MagicMock, patch

from anki_short_story.tts import (
    GEMINI_VOICES,
    OPENAI_VOICES,
    _pcm_to_wav,
    cleanup_tts_files,
    generate_speech,
    get_audio_mime_type,
    list_voices,
    save_tts_audio,
)

# ---------------------------------------------------------------------------
# generate_speech — dispatcher
# ---------------------------------------------------------------------------


class TestGenerateSpeech:
    """Tests for the main generate_speech dispatcher."""

    def test_returns_error_when_provider_empty(self):
        """Should return error when no TTS provider is configured."""
        audio, error = generate_speech("Hello", {"provider": ""})
        assert audio is None
        assert "not configured" in error

    def test_returns_error_when_provider_missing(self):
        """Should return error when provider key is absent."""
        audio, error = generate_speech("Hello", {})
        assert audio is None
        assert "not configured" in error

    def test_returns_error_when_api_key_empty(self):
        """Should return error when API key is empty."""
        config = {"provider": "openai", "openai": {"api_key": ""}}
        audio, error = generate_speech("Hello", config)
        assert audio is None
        assert "API key not configured" in error

    def test_returns_error_for_unknown_provider(self):
        """Should return error for unrecognized provider."""
        config = {"provider": "unknown", "unknown": {"api_key": "key"}}
        audio, error = generate_speech("Hello", config)
        assert audio is None
        assert "Unknown TTS provider" in error

    @patch("anki_short_story.tts._call_openai_tts")
    def test_dispatches_to_openai(self, mock_openai):
        """Should call OpenAI provider when configured."""
        mock_openai.return_value = (b"audio", None)
        config = {"provider": "openai", "openai": {"api_key": "sk-test"}}

        audio, error = generate_speech("Hello", config)

        assert audio == b"audio"
        assert error is None
        mock_openai.assert_called_once_with("Hello", {"api_key": "sk-test"})

    @patch("anki_short_story.tts._call_elevenlabs_tts")
    def test_dispatches_to_elevenlabs(self, mock_el):
        """Should call ElevenLabs provider when configured."""
        mock_el.return_value = (b"audio", None)
        config = {"provider": "elevenlabs", "elevenlabs": {"api_key": "key"}}

        audio, error = generate_speech("Hello", config)

        assert audio == b"audio"
        assert error is None

    @patch("anki_short_story.tts._call_gemini_tts")
    def test_dispatches_to_gemini(self, mock_gemini):
        """Should call Gemini provider when configured."""
        mock_gemini.return_value = (b"audio", None)
        config = {"provider": "gemini", "gemini": {"api_key": "key"}}

        audio, error = generate_speech("Hello", config)

        assert audio == b"audio"
        assert error is None


# ---------------------------------------------------------------------------
# OpenAI TTS
# ---------------------------------------------------------------------------


class TestOpenAITTS:
    """Tests for the OpenAI TTS provider."""

    @patch("anki_short_story.tts.urllib.request.urlopen")
    def test_successful_call(self, mock_urlopen):
        """Should return MP3 bytes on success."""
        mock_resp = MagicMock()
        mock_resp.read.return_value = b"fake-mp3-bytes"
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_resp

        config = {
            "provider": "openai",
            "openai": {"api_key": "sk-test", "voice": "nova", "model": "tts-1"},
        }
        audio, error = generate_speech("Hello world", config)

        assert audio == b"fake-mp3-bytes"
        assert error is None

    @patch("anki_short_story.tts.urllib.request.urlopen")
    def test_network_error(self, mock_urlopen):
        """Should return error on network failure."""
        import urllib.error
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")

        config = {
            "provider": "openai",
            "openai": {"api_key": "sk-test"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is None
        assert "network error" in error

    @patch("anki_short_story.tts.urllib.request.urlopen")
    def test_http_error(self, mock_urlopen):
        """Should return error on HTTP error."""
        import urllib.error
        err = urllib.error.HTTPError(
            "url", 401, "Unauthorized", {}, MagicMock(read=lambda: b"error"),
        )
        err.read = lambda: b"Unauthorized"
        mock_urlopen.side_effect = err

        config = {
            "provider": "openai",
            "openai": {"api_key": "bad-key"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is None
        assert "HTTP 401" in error


# ---------------------------------------------------------------------------
# ElevenLabs TTS
# ---------------------------------------------------------------------------


class TestElevenLabsTTS:
    """Tests for the ElevenLabs TTS provider."""

    def test_returns_error_when_voice_id_empty(self):
        """Should return error when voice_id is not selected."""
        config = {
            "provider": "elevenlabs",
            "elevenlabs": {"api_key": "key", "voice_id": ""},
        }
        audio, error = generate_speech("Hello", config)
        assert audio is None
        assert "voice not selected" in error

    @patch("anki_short_story.tts.urllib.request.urlopen")
    def test_successful_call(self, mock_urlopen):
        """Should return MP3 bytes on success."""
        mock_resp = MagicMock()
        mock_resp.read.return_value = b"fake-mp3-bytes"
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_resp

        config = {
            "provider": "elevenlabs",
            "elevenlabs": {"api_key": "key", "voice_id": "abc123"},
        }
        audio, error = generate_speech("Hello world", config)

        assert audio == b"fake-mp3-bytes"
        assert error is None


# ---------------------------------------------------------------------------
# Gemini TTS
# ---------------------------------------------------------------------------


class TestGeminiTTS:
    """Tests for the Gemini TTS provider."""

    @patch("anki_short_story.tts.urllib.request.urlopen")
    def test_successful_call_converts_pcm_to_wav(self, mock_urlopen):
        """Should convert PCM response to WAV bytes."""
        # Create fake PCM data (4 bytes = 2 samples)
        pcm_data = struct.pack("<hh", 100, -100)
        response_json = json.dumps({
            "candidates": [{
                "content": {
                    "parts": [{
                        "inlineData": {
                            "mimeType": "audio/L16;codec=pcm;rate=24000",
                            "data": __import__("base64").b64encode(pcm_data).decode(),
                        }
                    }]
                }
            }]
        }).encode("utf-8")

        mock_resp = MagicMock()
        mock_resp.read.return_value = response_json
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_resp

        config = {
            "provider": "gemini",
            "gemini": {"api_key": "key", "voice": "Kore"},
        }
        audio, error = generate_speech("Hello", config)

        assert error is None
        assert audio is not None
        # WAV header is 44 bytes + PCM data
        assert len(audio) == 44 + len(pcm_data)
        assert audio[:4] == b"RIFF"
        assert audio[8:12] == b"WAVE"


# ---------------------------------------------------------------------------
# PCM to WAV conversion
# ---------------------------------------------------------------------------


class TestPCMToWAV:
    """Tests for the PCM-to-WAV conversion utility."""

    def test_produces_valid_wav_header(self):
        """WAV output should start with correct RIFF/WAVE markers."""
        pcm = b"\x00" * 100
        wav = _pcm_to_wav(pcm)

        assert wav[:4] == b"RIFF"
        assert wav[8:12] == b"WAVE"
        assert wav[12:16] == b"fmt "
        assert wav[36:40] == b"data"

    def test_wav_file_size_correct(self):
        """WAV header should encode correct file size."""
        pcm = b"\x00" * 1000
        wav = _pcm_to_wav(pcm)

        # RIFF chunk size = file_size - 8 (RIFF + size field themselves)
        riff_size = struct.unpack_from("<I", wav, 4)[0]
        assert riff_size == len(wav) - 8

    def test_data_chunk_size_matches_pcm(self):
        """Data chunk size should equal PCM data length."""
        pcm = b"\x01\x02" * 500
        wav = _pcm_to_wav(pcm)

        data_size = struct.unpack_from("<I", wav, 40)[0]
        assert data_size == len(pcm)

    def test_pcm_data_preserved(self):
        """PCM bytes should appear unchanged after the header."""
        pcm = bytes(range(256)) * 4
        wav = _pcm_to_wav(pcm)

        assert wav[44:] == pcm

    def test_sample_rate_encoded(self):
        """Custom sample rate should be encoded in header."""
        pcm = b"\x00" * 10
        wav = _pcm_to_wav(pcm, sample_rate=48000)

        sample_rate = struct.unpack_from("<I", wav, 24)[0]
        assert sample_rate == 48000

    def test_empty_pcm(self):
        """Empty PCM data should produce valid 44-byte WAV header."""
        wav = _pcm_to_wav(b"")
        assert len(wav) == 44
        assert wav[:4] == b"RIFF"


# ---------------------------------------------------------------------------
# list_voices
# ---------------------------------------------------------------------------


class TestListVoices:
    """Tests for voice listing."""

    def test_openai_returns_hardcoded_list(self):
        """OpenAI should return hardcoded voice list without API call."""
        voices, error = list_voices("openai", {})
        assert error is None
        assert voices == OPENAI_VOICES
        assert len(voices) == 13

    def test_gemini_returns_hardcoded_list(self):
        """Gemini should return hardcoded voice list without API call."""
        voices, error = list_voices("gemini", {})
        assert error is None
        assert voices == GEMINI_VOICES
        assert len(voices) == 30

    def test_unknown_provider(self):
        """Unknown provider should return error."""
        voices, error = list_voices("unknown", {})
        assert voices is None
        assert "Unknown" in error

    def test_elevenlabs_returns_error_without_api_key(self):
        """ElevenLabs should return error when API key is missing."""
        voices, error = list_voices("elevenlabs", {"api_key": ""})
        assert voices is None
        assert "API key" in error

    @patch("anki_short_story.tts.urllib.request.urlopen")
    def test_elevenlabs_parses_voices(self, mock_urlopen):
        """ElevenLabs should parse voice metadata from API response."""
        response_data = {
            "voices": [
                {
                    "voice_id": "abc123",
                    "name": "Rachel",
                    "labels": {"accent": "american", "gender": "female"},
                },
                {
                    "voice_id": "def456",
                    "name": "Adam",
                    "labels": {"accent": "british", "gender": "male"},
                },
            ],
            "has_more": False,
        }
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(response_data).encode("utf-8")
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_resp

        voices, error = list_voices("elevenlabs", {"api_key": "key"})

        assert error is None
        assert len(voices) == 2
        assert voices[0]["id"] == "abc123"
        assert voices[0]["name"] == "Rachel"
        assert "american" in voices[0]["description"]
        assert "female" in voices[0]["description"]

    @patch("anki_short_story.tts.urllib.request.urlopen")
    def test_elevenlabs_handles_missing_labels(self, mock_urlopen):
        """ElevenLabs should handle voices without label metadata."""
        response_data = {
            "voices": [
                {
                    "voice_id": "abc123",
                    "name": "Custom Voice",
                    "labels": {},
                },
            ],
            "has_more": False,
        }
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(response_data).encode("utf-8")
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_resp

        voices, error = list_voices("elevenlabs", {"api_key": "key"})

        assert error is None
        assert voices[0]["description"] == "Custom Voice"


# ---------------------------------------------------------------------------
# save_tts_audio
# ---------------------------------------------------------------------------


class TestSaveTTSAudio:
    """Tests for audio file saving."""

    def test_saves_file_to_disk(self, tmp_path):
        """Should write audio bytes to a file."""
        audio = b"fake-audio-data"
        path = save_tts_audio(audio, str(tmp_path), "alloy")

        assert os.path.isfile(path)
        with open(path, "rb") as f:
            assert f.read() == audio

    def test_filename_format(self, tmp_path):
        """Filename should include tts_ prefix, timestamp, and voice name."""
        path = save_tts_audio(b"data", str(tmp_path), "nova")
        filename = os.path.basename(path)

        assert filename.startswith("tts_")
        assert "nova" in filename
        assert filename.endswith(".mp3")

    def test_wav_extension(self, tmp_path):
        """Should use .wav extension when is_wav is True."""
        path = save_tts_audio(b"data", str(tmp_path), "Kore", is_wav=True)
        assert path.endswith(".wav")

    def test_creates_directory(self, tmp_path):
        """Should create temp directory if it doesn't exist."""
        subdir = str(tmp_path / "nested" / "dir")
        path = save_tts_audio(b"data", subdir, "voice")

        assert os.path.isfile(path)

    def test_sanitizes_voice_name(self, tmp_path):
        """Should sanitize special characters in voice name."""
        path = save_tts_audio(b"data", str(tmp_path), "voice/with spaces!@#")
        filename = os.path.basename(path)

        assert "/" not in filename
        assert " " not in filename
        assert "!" not in filename


# ---------------------------------------------------------------------------
# cleanup_tts_files
# ---------------------------------------------------------------------------


class TestCleanupTTSFiles:
    """Tests for TTS temp file cleanup."""

    def test_removes_tts_files(self, tmp_path):
        """Should remove files matching tts_* pattern."""
        (tmp_path / "tts_123_voice.mp3").write_bytes(b"audio1")
        (tmp_path / "tts_456_voice.wav").write_bytes(b"audio2")

        cleanup_tts_files(str(tmp_path))

        assert not list(tmp_path.glob("tts_*"))

    def test_preserves_non_tts_files(self, tmp_path):
        """Should not remove files that don't match tts_* pattern."""
        (tmp_path / "tts_123_voice.mp3").write_bytes(b"audio")
        (tmp_path / "other_file.txt").write_text("keep me")

        cleanup_tts_files(str(tmp_path))

        assert (tmp_path / "other_file.txt").exists()
        assert not (tmp_path / "tts_123_voice.mp3").exists()

    def test_handles_missing_directory(self):
        """Should silently handle non-existent directory."""
        cleanup_tts_files("/nonexistent/directory")  # Should not raise

    def test_handles_empty_directory(self, tmp_path):
        """Should handle directory with no TTS files."""
        cleanup_tts_files(str(tmp_path))  # Should not raise


# ---------------------------------------------------------------------------
# get_audio_mime_type
# ---------------------------------------------------------------------------


class TestGetAudioMimeType:
    """Tests for MIME type resolution."""

    def test_gemini_returns_wav(self):
        assert get_audio_mime_type("gemini") == "audio/wav"

    def test_openai_returns_mpeg(self):
        assert get_audio_mime_type("openai") == "audio/mpeg"

    def test_elevenlabs_returns_mpeg(self):
        assert get_audio_mime_type("elevenlabs") == "audio/mpeg"


# ---------------------------------------------------------------------------
# cleanup_tts_files error handling
# ---------------------------------------------------------------------------


class TestCleanupTTSFilesErrorHandling:
    """Test error handling in cleanup_tts_files."""

    def test_handles_oserror_when_removing_file(self, tmp_path):
        """Should log but not raise when file removal fails."""
        from anki_short_story.tts import cleanup_tts_files

        tts_file = tmp_path / "tts_123_voice.mp3"
        tts_file.write_bytes(b"audio")

        # Make file read-only to trigger OSError on removal
        with patch("os.remove", side_effect=OSError("Permission denied")):
            cleanup_tts_files(str(tmp_path))  # Should not raise


# ---------------------------------------------------------------------------
# TTS provider error handling
# ---------------------------------------------------------------------------


class TestElevenLabsTTSErrors:
    """Test error handling for ElevenLabs TTS."""

    @patch("urllib.request.urlopen")
    def test_handles_http_error(self, mock_urlopen):
        """Should handle HTTPError and return error message."""
        from urllib.error import HTTPError

        from anki_short_story.tts import _call_elevenlabs_tts

        error = HTTPError(None, 401, "Unauthorized", {}, None)
        error.read = lambda: b'{"error": "Invalid API key"}'
        mock_urlopen.side_effect = error

        config = {"api_key": "bad_key", "voice_id": "voice123"}
        audio, error_msg = _call_elevenlabs_tts("Hello", config)

        assert audio is None
        assert "HTTP 401" in error_msg

    @patch("urllib.request.urlopen")
    def test_handles_http_error_with_unreadable_body(self, mock_urlopen):
        """Should handle HTTPError when body can't be read."""
        from urllib.error import HTTPError

        from anki_short_story.tts import _call_elevenlabs_tts

        error = HTTPError(None, 500, "Server Error", {}, None)
        error.read = MagicMock(side_effect=Exception("Can't read"))
        mock_urlopen.side_effect = error

        config = {"api_key": "key", "voice_id": "voice"}
        audio, error_msg = _call_elevenlabs_tts("Hello", config)

        assert audio is None
        assert "HTTP 500" in error_msg

    @patch("urllib.request.urlopen")
    def test_handles_url_error(self, mock_urlopen):
        """Should handle URLError (network errors)."""
        from urllib.error import URLError

        from anki_short_story.tts import _call_elevenlabs_tts

        mock_urlopen.side_effect = URLError("Network unreachable")

        config = {"api_key": "key", "voice_id": "voice"}
        audio, error_msg = _call_elevenlabs_tts("Hello", config)

        assert audio is None
        assert "network error" in error_msg.lower()

    @patch("urllib.request.urlopen")
    def test_handles_timeout(self, mock_urlopen):
        """Should handle timeout errors."""
        from anki_short_story.tts import _call_elevenlabs_tts

        mock_urlopen.side_effect = TimeoutError("Request timed out")

        config = {"api_key": "key", "voice_id": "voice"}
        audio, error_msg = _call_elevenlabs_tts("Hello", config)

        assert audio is None
        assert "network error" in error_msg.lower()


class TestGeminiTTSErrors:
    """Test error handling for Gemini TTS."""

    @patch("urllib.request.urlopen")
    def test_handles_http_error(self, mock_urlopen):
        """Should handle HTTPError and return error message."""
        from urllib.error import HTTPError

        from anki_short_story.tts import _call_gemini_tts

        error = HTTPError(None, 403, "Forbidden", {}, None)
        error.read = lambda: b'{"error": "API key invalid"}'
        mock_urlopen.side_effect = error

        config = {"api_key": "bad_key"}
        audio, error_msg = _call_gemini_tts("Hello", config)

        assert audio is None
        assert "HTTP 403" in error_msg

    @patch("urllib.request.urlopen")
    def test_handles_http_error_with_unreadable_body(self, mock_urlopen):
        """Should handle HTTPError when body can't be read."""
        from urllib.error import HTTPError

        from anki_short_story.tts import _call_gemini_tts

        error = HTTPError(None, 500, "Server Error", {}, None)
        error.read = MagicMock(side_effect=Exception("Can't read"))
        mock_urlopen.side_effect = error

        config = {"api_key": "key"}
        audio, error_msg = _call_gemini_tts("Hello", config)

        assert audio is None
        assert "HTTP 500" in error_msg

    @patch("urllib.request.urlopen")
    def test_handles_url_error(self, mock_urlopen):
        """Should handle URLError (network errors)."""
        from urllib.error import URLError

        from anki_short_story.tts import _call_gemini_tts

        mock_urlopen.side_effect = URLError("DNS lookup failed")

        config = {"api_key": "key"}
        audio, error_msg = _call_gemini_tts("Hello", config)

        assert audio is None
        assert "error" in error_msg.lower()

    @patch("urllib.request.urlopen")
    def test_handles_key_error(self, mock_urlopen):
        """Should handle malformed JSON response."""
        from anki_short_story.tts import _call_gemini_tts

        mock_response = MagicMock()
        mock_response.read.return_value = b'{"wrong": "structure"}'
        mock_response.__enter__.return_value = mock_response
        mock_response.__exit__.return_value = False
        mock_urlopen.return_value = mock_response

        config = {"api_key": "key"}
        audio, error_msg = _call_gemini_tts("Hello", config)

        assert audio is None
        assert "error" in error_msg.lower()

    @patch("urllib.request.urlopen")
    def test_handles_json_decode_error(self, mock_urlopen):
        """Should handle invalid JSON response."""
        from anki_short_story.tts import _call_gemini_tts

        mock_response = MagicMock()
        mock_response.read.return_value = b'not json'
        mock_response.__enter__.return_value = mock_response
        mock_response.__exit__.return_value = False
        mock_urlopen.return_value = mock_response

        config = {"api_key": "key"}
        audio, error_msg = _call_gemini_tts("Hello", config)

        assert audio is None
        assert "error" in error_msg.lower()

    @patch("urllib.request.urlopen")
    def test_handles_timeout(self, mock_urlopen):
        """Should handle timeout errors."""
        from anki_short_story.tts import _call_gemini_tts

        mock_urlopen.side_effect = TimeoutError("Request timed out")

        config = {"api_key": "key"}
        audio, error_msg = _call_gemini_tts("Hello", config)

        assert audio is None
        assert "error" in error_msg.lower()
