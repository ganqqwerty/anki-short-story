"""Tests for tts.py — text-to-speech API integration.

Tests use mocked urllib — no real API calls are made.
"""

import json
import os
import struct
from unittest.mock import MagicMock, patch

from anki_short_story.tts import (
    _pcm_to_wav,
    cleanup_tts_files,
    generate_speech,
    get_audio_mime_type,
    list_voices,
    save_tts_audio,
)


def _mock_response(data: bytes):
    """Create a mock urllib response returning raw bytes."""
    mock = MagicMock()
    mock.read.return_value = data
    mock.__enter__ = lambda s: s
    mock.__exit__ = MagicMock(return_value=False)
    return mock


def _mock_json_response(data: dict):
    return _mock_response(json.dumps(data).encode("utf-8"))


# ---------------------------------------------------------------------------
# get_audio_mime_type
# ---------------------------------------------------------------------------

class TestGetAudioMimeType:

    def test_openai_returns_mpeg(self):
        assert get_audio_mime_type("openai") == "audio/mpeg"

    def test_gemini_returns_wav(self):
        assert get_audio_mime_type("gemini") == "audio/wav"

    def test_elevenlabs_returns_mpeg(self):
        assert get_audio_mime_type("elevenlabs") == "audio/mpeg"

    def test_unknown_returns_mpeg_fallback(self):
        assert get_audio_mime_type("unknown_provider") == "audio/mpeg"

    def test_empty_string_returns_mpeg_fallback(self):
        assert get_audio_mime_type("") == "audio/mpeg"


# ---------------------------------------------------------------------------
# generate_speech
# ---------------------------------------------------------------------------

class TestGenerateSpeechOpenAI:

    @patch("urllib.request.urlopen")
    def test_success_returns_bytes(self, mock_urlopen):
        fake_mp3 = b"\xff\xfb\x90\x00" * 100  # fake MP3 header bytes
        mock_urlopen.return_value = _mock_response(fake_mp3)

        config = {
            "provider": "openai",
            "openai": {"api_key": "sk-test", "voice": "alloy", "model": "gpt-4o-mini-tts"},
        }
        audio, error = generate_speech("Hello world", config)

        assert audio == fake_mp3
        assert error is None

    @patch("urllib.request.urlopen")
    def test_auth_error_returns_none(self, mock_urlopen):
        import urllib.error
        err = urllib.error.HTTPError(url="", code=401, msg="Unauthorized", hdrs={}, fp=None)
        mock_urlopen.side_effect = err

        config = {
            "provider": "openai",
            "openai": {"api_key": "sk-bad", "voice": "alloy", "model": "gpt-4o-mini-tts"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is None
        assert error is not None
        assert "401" in error

    @patch("urllib.request.urlopen")
    def test_network_error_returns_error(self, mock_urlopen):
        import urllib.error
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")

        config = {
            "provider": "openai",
            "openai": {"api_key": "sk-test", "voice": "alloy", "model": "gpt-4o-mini-tts"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is None
        assert error is not None
        assert "network" in error.lower()

    @patch("urllib.request.urlopen")
    def test_timeout_returns_error(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("Request timed out")

        config = {
            "provider": "openai",
            "openai": {"api_key": "sk-test", "voice": "alloy", "model": "gpt-4o-mini-tts"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is None
        assert error is not None


class TestGenerateSpeechElevenLabs:

    @patch("urllib.request.urlopen")
    def test_success_returns_bytes(self, mock_urlopen):
        fake_mp3 = b"\xff\xfb" * 50
        mock_urlopen.return_value = _mock_response(fake_mp3)

        config = {
            "provider": "elevenlabs",
            "elevenlabs": {"api_key": "el-test", "voice_id": "voice123"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio == fake_mp3
        assert error is None

    def test_no_voice_id_returns_error(self):
        config = {
            "provider": "elevenlabs",
            "elevenlabs": {"api_key": "el-test", "voice_id": ""},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is None
        assert "voice not selected" in (error or "").lower()

    @patch("urllib.request.urlopen")
    def test_url_error_returns_error(self, mock_urlopen):
        import urllib.error
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")

        config = {
            "provider": "elevenlabs",
            "elevenlabs": {"api_key": "el-test", "voice_id": "voice123"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_timeout_returns_error(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("Request timed out")

        config = {
            "provider": "elevenlabs",
            "elevenlabs": {"api_key": "el-test", "voice_id": "voice123"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is None
        assert error is not None


class TestGenerateSpeechGemini:

    @patch("urllib.request.urlopen")
    def test_success_returns_wav_bytes(self, mock_urlopen):
        import base64
        fake_pcm = b"\x00\x01" * 100
        fake_b64 = base64.b64encode(fake_pcm).decode("ascii")
        response_data = {
            "candidates": [{
                "content": {
                    "parts": [{"inlineData": {"data": fake_b64}}]
                }
            }]
        }
        mock_urlopen.return_value = _mock_json_response(response_data)

        config = {
            "provider": "gemini",
            "gemini": {"api_key": "test-key", "voice": "Kore", "model": "gemini-2.5-flash-preview-tts"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is not None
        assert error is None
        # Should be WAV (starts with RIFF header)
        assert audio[:4] == b"RIFF"

    @patch("urllib.request.urlopen")
    def test_url_error_returns_error(self, mock_urlopen):
        import urllib.error
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")

        config = {
            "provider": "gemini",
            "gemini": {"api_key": "test-key", "voice": "Kore", "model": "gemini-2.5-flash-preview-tts"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is None
        assert error is not None

    @patch("urllib.request.urlopen")
    def test_timeout_returns_error(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("Request timed out")

        config = {
            "provider": "gemini",
            "gemini": {"api_key": "test-key", "voice": "Kore", "model": "gemini-2.5-flash-preview-tts"},
        }
        audio, error = generate_speech("Hello", config)

        assert audio is None
        assert error is not None


class TestGenerateSpeechEdgeCases:

    def test_empty_provider_returns_error(self):
        audio, error = generate_speech("Hello", {"provider": ""})
        assert audio is None
        assert error is not None

    def test_missing_api_key_returns_error(self):
        config = {"provider": "openai", "openai": {"api_key": ""}}
        audio, error = generate_speech("Hello", config)
        assert audio is None
        assert "API key" in (error or "")

    def test_unknown_provider_returns_error(self):
        config = {"provider": "foobar", "foobar": {"api_key": "key"}}
        audio, error = generate_speech("Hello", config)
        assert audio is None
        assert "Unknown" in (error or "")


# ---------------------------------------------------------------------------
# list_voices
# ---------------------------------------------------------------------------

class TestListVoices:

    def test_openai_returns_hardcoded_list(self):
        voices, error = list_voices("openai", {})
        assert error is None
        assert isinstance(voices, list)
        assert len(voices) > 0
        assert all("id" in v and "name" in v for v in voices)

    def test_gemini_returns_hardcoded_list(self):
        voices, error = list_voices("gemini", {})
        assert error is None
        assert isinstance(voices, list)
        assert len(voices) > 0

    @patch("urllib.request.urlopen")
    def test_elevenlabs_success_parses_response(self, mock_urlopen):
        response_data = {
            "voices": [
                {"voice_id": "v1", "name": "Alice", "labels": {"accent": "American", "gender": "female"}},
                {"voice_id": "v2", "name": "Bob", "labels": {}},
            ]
        }
        mock_urlopen.return_value = _mock_json_response(response_data)

        voices, error = list_voices("elevenlabs", {"api_key": "el-test"})

        assert error is None
        assert len(voices) == 2
        assert voices[0]["id"] == "v1"
        assert voices[0]["name"] == "Alice"
        assert "Alice" in voices[0]["description"]

    @patch("urllib.request.urlopen")
    def test_elevenlabs_auth_error(self, mock_urlopen):
        import urllib.error
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="", code=401, msg="Unauthorized", hdrs={}, fp=None
        )

        voices, error = list_voices("elevenlabs", {"api_key": "bad-key"})

        assert voices is None
        assert error is not None
        assert "401" in error

    @patch("urllib.request.urlopen")
    def test_elevenlabs_handles_missing_labels(self, mock_urlopen):
        """ElevenLabs should handle voices with no label metadata."""
        response_data = {
            "voices": [
                {"voice_id": "abc123", "name": "NoLabels"},
            ]
        }
        mock_urlopen.return_value = _mock_json_response(response_data)

        voices, error = list_voices("elevenlabs", {"api_key": "el-test"})

        assert error is None
        assert len(voices) == 1
        assert voices[0]["id"] == "abc123"
        assert voices[0]["name"] == "NoLabels"

    def test_unknown_provider_returns_error(self):
        voices, error = list_voices("unknown_provider", {})
        assert voices is None
        assert "Unknown" in (error or "")


# ---------------------------------------------------------------------------
# save_tts_audio / cleanup_tts_files
# ---------------------------------------------------------------------------

class TestSaveTtsAudio:

    def test_creates_file_with_mp3_extension(self, tmp_path):
        audio = b"\xff\xfb" * 10
        path = save_tts_audio(audio, str(tmp_path), "alloy", is_wav=False)
        assert os.path.isfile(path)
        assert path.endswith(".mp3")

    def test_creates_file_with_wav_extension(self, tmp_path):
        audio = b"RIFF" + b"\x00" * 36
        path = save_tts_audio(audio, str(tmp_path), "Kore", is_wav=True)
        assert os.path.isfile(path)
        assert path.endswith(".wav")

    def test_file_contains_correct_bytes(self, tmp_path):
        audio = b"\xde\xad\xbe\xef"
        path = save_tts_audio(audio, str(tmp_path), "voice", is_wav=False)
        with open(path, "rb") as f:
            assert f.read() == audio

    def test_creates_directory_if_missing(self, tmp_path):
        subdir = str(tmp_path / "nested" / "dir")
        audio = b"\x00" * 10
        path = save_tts_audio(audio, subdir, "v", is_wav=False)
        assert os.path.isfile(path)

    def test_filename_starts_with_tts_prefix(self, tmp_path):
        path = save_tts_audio(b"data", str(tmp_path), "nova", is_wav=False)
        assert os.path.basename(path).startswith("tts_")

    def test_sanitizes_special_chars_in_voice_name(self, tmp_path):
        path = save_tts_audio(b"data", str(tmp_path), "voice/with spaces!@#", is_wav=False)
        filename = os.path.basename(path)
        assert "/" not in filename
        assert " " not in filename


class TestCleanupTtsFiles:

    def test_removes_tts_prefixed_files(self, tmp_path):
        tts_file = tmp_path / "tts_12345_alloy.mp3"
        tts_file.write_bytes(b"\xff\xfb")
        other_file = tmp_path / "keep_me.txt"
        other_file.write_text("important")

        cleanup_tts_files(str(tmp_path))

        assert not tts_file.exists()
        assert other_file.exists()

    def test_leaves_non_tts_files(self, tmp_path):
        keep_file = tmp_path / "not_tts.mp3"
        keep_file.write_bytes(b"\xff\xfb")

        cleanup_tts_files(str(tmp_path))

        assert keep_file.exists()

    def test_nonexistent_dir_does_not_raise(self):
        cleanup_tts_files("/tmp/definitely_does_not_exist_xyz_abc")

    def test_handles_oserror_silently(self, tmp_path):
        tts_file = tmp_path / "tts_123_voice.mp3"
        tts_file.write_bytes(b"audio")
        with patch("os.remove", side_effect=OSError("Permission denied")):
            cleanup_tts_files(str(tmp_path))  # should not raise


# ---------------------------------------------------------------------------
# _pcm_to_wav
# ---------------------------------------------------------------------------

class TestPcmToWav:

    def test_output_starts_with_riff_header(self):
        pcm = b"\x00\x01" * 100
        wav = _pcm_to_wav(pcm)
        assert wav[:4] == b"RIFF"

    def test_wave_identifier_present(self):
        wav = _pcm_to_wav(b"\x00" * 100)
        assert wav[8:12] == b"WAVE"

    def test_fmt_chunk_present(self):
        wav = _pcm_to_wav(b"\x00" * 100)
        assert wav[12:16] == b"fmt "

    def test_data_chunk_present(self):
        wav = _pcm_to_wav(b"\x00" * 100)
        assert wav[36:40] == b"data"

    def test_pcm_data_appended_at_end(self):
        pcm = b"\xde\xad\xbe\xef"
        wav = _pcm_to_wav(pcm)
        assert wav.endswith(pcm)

    def test_file_size_in_header_matches(self):
        pcm = b"\x00" * 200
        wav = _pcm_to_wav(pcm)
        # RIFF chunk size is at bytes 4-7 (little-endian), = file_size - 8
        file_size = struct.unpack_from("<I", wav, 4)[0]
        assert file_size == len(wav) - 8

    def test_sample_rate_stored_correctly(self):
        pcm = b"\x00" * 48
        wav = _pcm_to_wav(pcm, sample_rate=24000)
        # Sample rate is at bytes 24-27 in WAV header
        sample_rate = struct.unpack_from("<I", wav, 24)[0]
        assert sample_rate == 24000

    def test_empty_pcm_produces_44_byte_header(self):
        wav = _pcm_to_wav(b"")
        assert len(wav) == 44
        assert wav[:4] == b"RIFF"


@patch("urllib.request.urlopen")
def test_elevenlabs_sends_selected_model(mock_urlopen):
    mock_urlopen.return_value = _mock_response(b"mp3")
    generate_speech("Hallo", {
        "provider": "elevenlabs",
        "elevenlabs": {"api_key": "test", "voice_id": "abc", "model": "eleven_v3"},
    })
    assert json.loads(mock_urlopen.call_args.args[0].data)["model_id"] == "eleven_v3"


@patch("urllib.request.urlopen")
def test_gemini_speech_interaction(mock_urlopen):
    import base64

    wav = _pcm_to_wav(b"abcd")
    mock_urlopen.return_value = _mock_json_response({
        "steps": [{"type": "model_output", "content": [
            {"type": "audio", "data": base64.b64encode(wav).decode()},
        ]}],
    })
    config = {"provider": "gemini", "gemini": {"api_key": "test", "voice": "Puck"}}
    assert generate_speech("Hallo", config) == (wav, None)
    request = mock_urlopen.call_args.args[0]
    assert request.full_url.endswith("/v1beta/interactions")
    assert request.get_header("X-goog-api-key") == "test"
    body = json.loads(request.data)
    assert body["model"] == "gemini-3.8-flash-tts"
    assert body["generation_config"]["speech_config"] == [{"voice": "Puck"}]
    assert body["store"] is False


@patch("urllib.request.urlopen")
def test_gemini_rejects_empty_audio(mock_urlopen):
    mock_urlopen.return_value = _mock_json_response({
        "steps": [{"type": "model_output", "content": [{"type": "audio", "data": ""}]}],
    })
    audio, error = generate_speech("Hallo", {"provider": "gemini", "gemini": {"api_key": "key"}})
    assert audio is None
    assert error and "empty audio" in error
