"""Text-to-Speech configuration tab for the settings dialog.

This tab allows users to configure:
- TTS provider (OpenAI, ElevenLabs, Gemini, or Disabled)
- Per-provider API key
- Voice selection (hardcoded for OpenAI/Gemini, fetched for ElevenLabs)
- Model selection
- Test voice playback
"""

from __future__ import annotations

import logging
import os
import threading

from aqt.qt import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger(__name__)

# UI color constants
_COLOR_ERROR = "_COLOR_ERROR"
_COLOR_INACTIVE = "_COLOR_INACTIVE"

TTS_PROVIDERS: dict[str, dict[str, str]] = {
    "": {
        "label": "Disabled",
        "api_key_label": "API Key:",
        "default_model": "",
        "api_key_url": "",
        "pricing_url": "",
    },
    "openai": {
        "label": "OpenAI",
        "api_key_label": "OpenAI API Key:",
        "default_model": "gpt-4o-mini-tts",
        "api_key_url": "https://platform.openai.com/api-keys",
        "pricing_url": "https://openai.com/api/pricing/",
    },
    "elevenlabs": {
        "label": "ElevenLabs",
        "api_key_label": "ElevenLabs API Key:",
        "default_model": "eleven_multilingual_v2",
        "api_key_url": "https://elevenlabs.io/app/settings/api-keys",
        "pricing_url": "https://elevenlabs.io/pricing",
    },
    "gemini": {
        "label": "Gemini",
        "api_key_label": "Gemini API Key:",
        "default_model": "gemini-2.5-flash-preview-tts",
        "api_key_url": "https://aistudio.google.com/apikey",
        "pricing_url": "https://ai.google.dev/pricing",
    },
}
TTS_PROVIDER_KEYS = list(TTS_PROVIDERS.keys())

OPENAI_MODELS = ["gpt-4o-mini-tts", "tts-1", "tts-1-hd"]
GEMINI_MODELS = ["gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"]

TEST_SENTENCE = (
    "We all love good stories. "
    "Short story addon will help you in your language journey!"
)


def _build_api_key_help(provider_key: str) -> str:
    """Build HTML help text with API key and pricing links for the given TTS provider."""
    info = TTS_PROVIDERS.get(provider_key, TTS_PROVIDERS[""])
    if not provider_key or not info.get("api_key_url"):
        return ""
    label = info["label"]
    key_url = info["api_key_url"]
    pricing_url = info["pricing_url"]
    return (
        f'Create an account at {label}. Each API call costs a small amount of money. '
        f'<a href="{key_url}">Get API key</a> | '
        f'<a href="{pricing_url}">Pricing</a>'
    )


class TTSWidgets:
    """Container for TTS tab widgets."""

    def __init__(
        self,
        provider_combo: QComboBox,
        api_key_label: QLabel,
        api_key_input: QLineEdit,
        api_key_help_label: QLabel,
        model_combo: QComboBox,
        voice_combo: QComboBox,
        status_label: QLabel,
    ):
        self.provider_combo = provider_combo
        self.api_key_label = api_key_label
        self.api_key_input = api_key_input
        self.api_key_help_label = api_key_help_label
        self.model_combo = model_combo
        self.voice_combo = voice_combo
        self.status_label = status_label
        # Per-provider saved state: {provider_key: {api_key, voice_id, voice_name}}
        self._provider_state: dict[str, dict[str, str]] = {}


def _populate_static_voices(
    voice_combo: QComboBox,
    status_label: QLabel,
    provider: str,
    provider_config: dict,
) -> None:
    """Populate voices for OpenAI/Gemini (hardcoded lists, no API call)."""
    from ..tts import list_voices

    voices, error = list_voices(provider, provider_config)
    if error:
        status_label.setStyleSheet("_COLOR_ERROR")
        status_label.setText(error)
        return
    for v in voices or []:
        voice_combo.addItem(v.get("description", v["name"]), v["id"])
    _select_voice(voice_combo, provider_config, provider)


def _populate_elevenlabs_voices(
    voice_combo: QComboBox,
    status_label: QLabel,
    provider: str,
    provider_config: dict,
) -> None:
    """Populate voices for ElevenLabs (fetch in background thread)."""
    from ..tts import list_voices

    api_key = provider_config.get("api_key", "")
    if not api_key:
        status_label.setStyleSheet("_COLOR_INACTIVE")
        status_label.setText("Enter API key, then voices will load.")
        return

    status_label.setStyleSheet("_COLOR_INACTIVE")
    status_label.setText("Loading voices...")

    def _fetch() -> None:
        from aqt import mw

        voices, error = list_voices(provider, provider_config)

        def _update() -> None:
            if error:
                status_label.setStyleSheet("_COLOR_ERROR")
                status_label.setText(error)
            else:
                voice_combo.clear()
                for v in voices or []:
                    voice_combo.addItem(v.get("description", v["name"]), v["id"])
                _select_voice(voice_combo, provider_config, provider)
                status_label.setStyleSheet("color: green")
                status_label.setText(f"{len(voices or [])} voices loaded")

        mw.taskman.run_on_main(_update)

    threading.Thread(target=_fetch, daemon=True).start()


def _populate_voices(
    voice_combo: QComboBox,
    status_label: QLabel,
    provider: str,
    provider_config: dict,
) -> None:
    """Populate the voice dropdown for the current provider.

    OpenAI/Gemini: immediate (hardcoded lists).
    ElevenLabs: background thread (API call).
    """
    voice_combo.clear()

    if not provider:
        return

    if provider in ("openai", "gemini"):
        _populate_static_voices(voice_combo, status_label, provider, provider_config)
    else:  # ElevenLabs
        _populate_elevenlabs_voices(voice_combo, status_label, provider, provider_config)


def _select_voice(
    voice_combo: QComboBox, provider_config: dict, provider: str,
) -> None:
    """Select the saved voice in the combo, or the default."""
    if provider == "elevenlabs":
        saved = provider_config.get("voice_id", "")
    else:
        saved = provider_config.get("voice", "")
    if saved:
        idx = voice_combo.findData(saved)
        if idx >= 0:
            voice_combo.setCurrentIndex(idx)


def _play_test_audio(
    audio_bytes: bytes,
    provider: str,
    voice_combo: QComboBox,
    status_label: QLabel,
) -> None:
    """Save and play test audio through Anki's audio player."""
    from aqt import mw

    from ..tts import get_audio_mime_type, save_tts_audio

    is_wav = provider == "gemini"
    mime = get_audio_mime_type(provider)
    temp_dir = os.path.join(mw.pm.profileFolder(), "temp", "anki_short_story")
    voice_name = voice_combo.currentData() or "test"
    path = save_tts_audio(audio_bytes, temp_dir, voice_name, is_wav=is_wav)
    logger.debug("Test voice saved to %s (mime=%s)", path, mime)

    try:
        from aqt.sound import av_player
        av_player.play_file(path)
        status_label.setStyleSheet("color: green")
        status_label.setText("Playing test audio...")
    except Exception as e:
        logger.debug("av_player failed: %s", e)
        status_label.setStyleSheet("_COLOR_ERROR")
        status_label.setText(f"Playback failed: {e}")


def _build_tts_config(
    provider: str,
    api_key: str,
    voice_combo: QComboBox,
    model_combo: QComboBox,
) -> dict:
    """Build TTS config from UI widget values."""
    provider_config: dict[str, str] = {"api_key": api_key}
    if provider == "elevenlabs":
        provider_config["voice_id"] = voice_combo.currentData() or ""
    else:
        provider_config["voice"] = voice_combo.currentData() or ""
    if model_combo.currentText():
        provider_config["model"] = model_combo.currentText()
    return {"provider": provider, provider: provider_config}


def _on_test_voice(
    provider_combo: QComboBox,
    api_key_input: QLineEdit,
    model_combo: QComboBox,
    voice_combo: QComboBox,
    status_label: QLabel,
    test_btn: QPushButton,
) -> None:
    """Generate and play test audio in background thread."""
    from aqt import mw

    from ..tts import generate_speech

    provider = provider_combo.currentData()
    if not provider:
        status_label.setStyleSheet("_COLOR_ERROR")
        status_label.setText("Select a TTS provider first.")
        return

    api_key = api_key_input.text()
    if not api_key:
        status_label.setStyleSheet("_COLOR_ERROR")
        status_label.setText("Enter an API key first.")
        return

    tts_config = _build_tts_config(provider, api_key, voice_combo, model_combo)

    test_btn.setEnabled(False)
    status_label.setStyleSheet("_COLOR_INACTIVE")
    status_label.setText("Generating test audio...")

    def _worker() -> None:
        audio_bytes, error = generate_speech(TEST_SENTENCE, tts_config)

        def _finish() -> None:
            test_btn.setEnabled(True)
            if error or audio_bytes is None:
                status_label.setStyleSheet("_COLOR_ERROR")
                status_label.setText(error or "No audio data received")
                return
            _play_test_audio(audio_bytes, provider, voice_combo, status_label)

        mw.taskman.run_on_main(_finish)

    threading.Thread(target=_worker, daemon=True).start()


def _populate_model_combo(
    model_combo: QComboBox, provider: str, tts_config: dict,
) -> None:
    """Populate the model dropdown for the given provider."""
    model_combo.clear()
    if provider == "openai":
        model_combo.addItems(OPENAI_MODELS)
    elif provider == "gemini":
        model_combo.addItems(GEMINI_MODELS)
    elif provider == "elevenlabs":
        model_combo.addItem("eleven_multilingual_v2")
        model_combo.setEnabled(False)
    else:
        model_combo.setEnabled(False)
        return
    model_combo.setEnabled(provider != "elevenlabs")
    saved_model = tts_config.get(provider, {}).get("model", "")
    if saved_model:
        idx = model_combo.findText(saved_model)
        if idx >= 0:
            model_combo.setCurrentIndex(idx)
        else:
            model_combo.setEditText(saved_model)


def _save_provider_state_from_ui(widgets: TTSWidgets) -> None:
    """Save current UI widget values into the per-provider state dict."""
    pkey = widgets.provider_combo.currentData()
    if not pkey:
        return
    state = widgets._provider_state.setdefault(pkey, {})
    state["api_key"] = widgets.api_key_input.text()
    if widgets.model_combo.currentText():
        state["model"] = widgets.model_combo.currentText()
    if pkey == "elevenlabs":
        state["voice_id"] = widgets.voice_combo.currentData() or ""
        state["voice_name"] = widgets.voice_combo.currentText() or ""
    else:
        state["voice"] = widgets.voice_combo.currentData() or ""


def create_tts_tab(config: dict) -> tuple[QWidget, TTSWidgets]:
    """Create the 'Text-to-Speech' tab.

    Args:
        config: Current add-on configuration.

    Returns:
        Tuple of (tab widget, TTSWidgets instance).
    """
    tab = QWidget()
    layout = QVBoxLayout(tab)

    tts_config = config.get("tts", {})
    current_provider = tts_config.get("provider", "")

    # Provider dropdown
    layout.addWidget(QLabel("TTS Provider:"))
    provider_combo = QComboBox()
    for key in TTS_PROVIDER_KEYS:
        provider_combo.addItem(TTS_PROVIDERS[key]["label"], key)
    current_index = (
        TTS_PROVIDER_KEYS.index(current_provider)
        if current_provider in TTS_PROVIDER_KEYS
        else 0
    )
    provider_combo.setCurrentIndex(current_index)
    layout.addWidget(provider_combo)

    # API Key
    provider_info = TTS_PROVIDERS.get(current_provider, TTS_PROVIDERS[""])
    api_key_label = QLabel(provider_info["api_key_label"])
    layout.addWidget(api_key_label)
    api_key_input = QLineEdit()
    api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
    api_key_input.setText(
        tts_config.get(current_provider, {}).get("api_key", "")
        if current_provider
        else ""
    )
    layout.addWidget(api_key_input)

    api_key_help_label = QLabel(_build_api_key_help(current_provider))
    api_key_help_label.setOpenExternalLinks(True)
    api_key_help_label.setWordWrap(True)
    api_key_help_label.setVisible(bool(current_provider))
    layout.addWidget(api_key_help_label)

    # Model dropdown
    layout.addWidget(QLabel("Model:"))
    model_combo = QComboBox()
    model_combo.setEditable(True)
    layout.addWidget(model_combo)

    # Voice dropdown
    layout.addWidget(QLabel("Voice:"))
    voice_combo = QComboBox()
    layout.addWidget(voice_combo)

    # Status label
    status_label = QLabel("")
    status_label.setWordWrap(True)
    layout.addWidget(status_label)

    # Test Voice button
    btn_row = QHBoxLayout()
    test_btn = QPushButton("Test Voice")
    btn_row.addWidget(test_btn)
    btn_row.addStretch()
    layout.addLayout(btn_row)

    layout.addStretch()

    # Build widgets container
    widgets = TTSWidgets(
        provider_combo, api_key_label, api_key_input, api_key_help_label,
        model_combo, voice_combo, status_label,
    )

    # Store initial per-provider state from config
    for pkey in ("openai", "elevenlabs", "gemini"):
        widgets._provider_state[pkey] = dict(tts_config.get(pkey, {}))

    # Wire up event handlers
    _connect_tts_tab_signals(widgets, tts_config, test_btn)

    # Initial population
    _populate_model_combo(model_combo, current_provider, tts_config)
    if current_provider:
        provider_config = dict(tts_config.get(current_provider, {}))
        provider_config["api_key"] = api_key_input.text()
        _populate_voices(voice_combo, status_label, current_provider, provider_config)

    # Disable controls if no provider
    if not current_provider:
        api_key_input.setEnabled(False)
        model_combo.setEnabled(False)
        voice_combo.setEnabled(False)
        test_btn.setEnabled(False)

    return tab, widgets


def _connect_tts_tab_signals(
    widgets: TTSWidgets, tts_config: dict, test_btn: QPushButton,
) -> None:
    """Connect Qt signals for the TTS settings tab."""

    def _on_provider_changed(index: int) -> None:
        _save_provider_state_from_ui(widgets)
        provider = widgets.provider_combo.itemData(index)
        info = TTS_PROVIDERS.get(provider, TTS_PROVIDERS[""])
        widgets.api_key_label.setText(info["api_key_label"])
        widgets.api_key_help_label.setText(_build_api_key_help(provider))
        widgets.api_key_help_label.setVisible(bool(provider))

        state = widgets._provider_state.get(provider, {})
        widgets.api_key_input.setText(state.get("api_key", ""))

        _populate_model_combo(widgets.model_combo, provider, tts_config)

        provider_config = dict(state)
        provider_config["api_key"] = widgets.api_key_input.text()
        _populate_voices(
            widgets.voice_combo, widgets.status_label, provider, provider_config,
        )

        enabled = bool(provider)
        widgets.api_key_input.setEnabled(enabled)
        widgets.voice_combo.setEnabled(enabled)
        test_btn.setEnabled(enabled)
        if not provider:
            widgets.status_label.setText("")

    def _on_api_key_changed() -> None:
        provider = widgets.provider_combo.currentData()
        if provider == "elevenlabs":
            state = widgets._provider_state.setdefault(provider, {})
            state["api_key"] = widgets.api_key_input.text()
            _populate_voices(
                widgets.voice_combo, widgets.status_label, provider,
                {"api_key": widgets.api_key_input.text()},
            )

    widgets.provider_combo.currentIndexChanged.connect(_on_provider_changed)
    widgets.api_key_input.editingFinished.connect(_on_api_key_changed)

    test_btn.clicked.connect(
        lambda: _on_test_voice(
            widgets.provider_combo, widgets.api_key_input, widgets.model_combo,
            widgets.voice_combo, widgets.status_label, test_btn,
        ),
    )


def save_tts_config(widgets: TTSWidgets) -> dict:
    """Extract TTS configuration from UI widgets.

    Args:
        widgets: TTSWidgets instance from create_tts_tab().

    Returns:
        Dictionary with tts configuration.
    """
    _save_provider_state_from_ui(widgets)

    provider = widgets.provider_combo.currentData() or ""
    result: dict = {"provider": provider}
    for pkey in ("openai", "elevenlabs", "gemini"):
        result[pkey] = dict(widgets._provider_state.get(pkey, {}))

    return result
