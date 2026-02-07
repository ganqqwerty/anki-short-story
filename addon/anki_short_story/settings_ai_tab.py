"""AI services configuration tab for the settings dialog.

This tab allows users to configure:
- OpenAI API key
- Model selection
- Prompt template for story generation
"""

from aqt.qt import (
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


class AIServicesWidgets:
    """Container for AI services tab widgets."""

    def __init__(self, api_key_input: QLineEdit, model_input: QLineEdit,
                 template_input: QPlainTextEdit):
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

    # API Key
    layout.addWidget(QLabel("OpenAI API Key:"))
    api_key_input = QLineEdit()
    api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
    api_key_input.setText(config.get("llm", {}).get("api_key", ""))
    layout.addWidget(api_key_input)

    # Model
    layout.addWidget(QLabel("Model:"))
    model_input = QLineEdit()
    model_input.setText(config.get("llm", {}).get("model", "gpt-4o-mini"))
    layout.addWidget(model_input)

    # Prompt Template
    layout.addWidget(QLabel("Prompt Template (Jinja2):"))
    template_input = QPlainTextEdit()
    template_input.setPlainText(
        config.get("llm", {}).get("prompt_template", DEFAULT_TEMPLATE)
    )
    template_input.setMinimumHeight(150)
    layout.addWidget(template_input)

    widgets = AIServicesWidgets(api_key_input, model_input, template_input)
    return tab, widgets


def save_ai_config(widgets: AIServicesWidgets, existing_config: dict) -> dict:
    """Extract AI configuration from UI widgets.

    Args:
        widgets: AIServicesWidgets instance from create_ai_services_tab()
        existing_config: Current config to preserve max_tokens and provider

    Returns:
        Dictionary with llm configuration
    """
    return {
        "provider": "openai",
        "api_key": widgets.api_key_input.text(),
        "model": widgets.model_input.text(),
        "prompt_template": widgets.template_input.toPlainText(),
        "max_tokens": existing_config.get("llm", {}).get("max_tokens", 1000),
    }
