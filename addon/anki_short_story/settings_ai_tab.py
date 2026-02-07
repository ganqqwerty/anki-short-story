"""AI services configuration tab for the settings dialog.

This tab allows users to configure:
- LLM provider (OpenAI, Gemini, Anthropic)
- API key
- Model selection
- Prompt template for story generation
"""

from aqt.qt import (
    QComboBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

DEFAULT_TEMPLATE = """Please create a short story with the words I need to learn in German.
I will give you a list of words, and in brackets, there will be a context in which I encountered them.
The separator is |||.
Here is the list:
{% for card in cards %}{{ card.word }} ({{ card.sentence }}){% if not loop.last %} ||| {% endif %}{% endfor %}"""

PROVIDERS: dict[str, dict[str, str]] = {
    "openai": {"label": "OpenAI", "api_key_label": "OpenAI API Key:", "default_model": "gpt-4o-mini"},
    "gemini": {"label": "Gemini", "api_key_label": "Gemini API Key:", "default_model": "gemini-2.0-flash"},
    "anthropic": {"label": "Anthropic", "api_key_label": "Anthropic API Key:", "default_model": "claude-sonnet-4-5-20250929"},
}
PROVIDER_KEYS = list(PROVIDERS.keys())


class AIServicesWidgets:
    """Container for AI services tab widgets."""

    def __init__(self, provider_combo: QComboBox, api_key_label: QLabel,
                 api_key_input: QLineEdit, model_input: QLineEdit,
                 template_input: QPlainTextEdit):
        self.provider_combo = provider_combo
        self.api_key_label = api_key_label
        self.api_key_input = api_key_input
        self.model_input = model_input
        self.template_input = template_input


def create_ai_services_tab(config: dict) -> tuple[QWidget, AIServicesWidgets]:
    """Create the 'AI services' tab.

    Args:
        config: Current add-on configuration

    Returns:
        Tuple of (tab widget, AIServicesWidgets instance)
    """
    tab = QWidget()
    layout = QVBoxLayout(tab)

    llm_config = config.get("llm", {})
    current_provider = llm_config.get("provider", "openai")

    # Provider dropdown
    layout.addWidget(QLabel("Provider:"))
    provider_combo = QComboBox()
    for key in PROVIDER_KEYS:
        provider_combo.addItem(PROVIDERS[key]["label"], key)
    current_index = PROVIDER_KEYS.index(current_provider) if current_provider in PROVIDER_KEYS else 0
    provider_combo.setCurrentIndex(current_index)
    layout.addWidget(provider_combo)

    # API Key (label updates when provider changes)
    api_key_label = QLabel(PROVIDERS.get(current_provider, PROVIDERS["openai"])["api_key_label"])
    layout.addWidget(api_key_label)
    api_key_input = QLineEdit()
    api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
    api_key_input.setText(llm_config.get("api_key", ""))
    layout.addWidget(api_key_input)

    # Model
    layout.addWidget(QLabel("Model:"))
    model_input = QLineEdit()
    model_input.setText(llm_config.get("model", "gpt-4o-mini"))
    layout.addWidget(model_input)

    # Prompt Template
    layout.addWidget(QLabel("Prompt Template (Jinja2):"))
    template_input = QPlainTextEdit()
    template_input.setPlainText(llm_config.get("prompt_template", DEFAULT_TEMPLATE))
    template_input.setMinimumHeight(150)
    layout.addWidget(template_input)

    # Update label and default model when provider changes
    def on_provider_changed(index: int) -> None:
        provider_key = provider_combo.itemData(index)
        info = PROVIDERS.get(provider_key, PROVIDERS["openai"])
        api_key_label.setText(info["api_key_label"])
        # Only swap model if current value is a known default (don't overwrite custom models)
        current_model = model_input.text()
        known_defaults = {p["default_model"] for p in PROVIDERS.values()}
        if current_model in known_defaults or current_model == "":
            model_input.setText(info["default_model"])

    provider_combo.currentIndexChanged.connect(on_provider_changed)

    widgets = AIServicesWidgets(provider_combo, api_key_label, api_key_input,
                                model_input, template_input)
    return tab, widgets


def save_ai_config(widgets: AIServicesWidgets, existing_config: dict) -> dict:
    """Extract AI configuration from UI widgets.

    Args:
        widgets: AIServicesWidgets instance from create_ai_services_tab()
        existing_config: Current config to preserve max_tokens

    Returns:
        Dictionary with llm configuration
    """
    return {
        "provider": widgets.provider_combo.currentData(),
        "api_key": widgets.api_key_input.text(),
        "model": widgets.model_input.text(),
        "prompt_template": widgets.template_input.toPlainText(),
        "max_tokens": existing_config.get("llm", {}).get("max_tokens", 1000),
    }
