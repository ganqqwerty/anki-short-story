"""AI services configuration tab for the settings dialog.

This tab allows users to configure:
- LLM provider (OpenAI, Gemini, Anthropic)
- API key
- Model selection
- Prompt template for story generation
"""

from typing import cast

from aqt.qt import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

DEFAULT_TEMPLATE = """Please create a short story with the words I need to learn in German.
I will give you a list of words, and in brackets, there will be a context in which I encountered them. I give the
context so that you understand, in which meaning the word has been used.
The order, in which the words occur in text is not important: so plot is first and foremost priority.
The story should include 3 paragraphs of text an maybe a small dialog fragment. 
You can use the words I given in multiple places, or you can omit some of them if they don't fit to the story.
You can use the form of the word or turn the adjective into verb or noun or vise versa.
If you do that, please write in the brackets the form I have given too.
There should be a conflict in the story that stems from characters.
It's possible that the words I will give will have some kind of markup - do not include this markup into the story.
The story should be written using easy language and grammar.  

The separator is |||.
Here is the list of the words in the context I encountered them:
{% for card in cards %}{{ card.word }} ({{ card.sentence }}){% if not loop.last %} ||| {% endif %}{% endfor %}"""

PROVIDERS: dict[str, dict[str, str]] = {
    "openai": {
        "label": "OpenAI",
        "api_key_label": "OpenAI API Key:",
        "default_model": "gpt-4o-mini",
        "api_key_url": "https://platform.openai.com/api-keys",
        "pricing_url": "https://openai.com/api/pricing/",
    },
    "gemini": {
        "label": "Gemini",
        "api_key_label": "Gemini API Key:",
        "default_model": "gemini-2.0-flash",
        "api_key_url": "https://aistudio.google.com/apikey",
        "pricing_url": "https://ai.google.dev/pricing",
    },
    "anthropic": {
        "label": "Anthropic",
        "api_key_label": "Anthropic API Key:",
        "default_model": "claude-sonnet-4-5-20250929",
        "api_key_url": "https://console.anthropic.com/settings/keys",
        "pricing_url": "https://www.anthropic.com/pricing",
    },
    "grok": {
        "label": "Grok (xAI)",
        "api_key_label": "Grok API Key:",
        "default_model": "grok-4-1-fast",
        "api_key_url": "https://console.x.ai/",
        "pricing_url": "https://x.ai/api",
    },
    "deepseek": {
        "label": "DeepSeek",
        "api_key_label": "DeepSeek API Key:",
        "default_model": "deepseek-chat",
        "api_key_url": "https://platform.deepseek.com/",
        "pricing_url": "https://api-docs.deepseek.com/quick_start/pricing",
    },
    "qwen": {
        "label": "Qwen (Alibaba Cloud)",
        "api_key_label": "Qwen API Key:",
        "default_model": "qwen-max",
        "api_key_url": "https://bailian.console.aliyun.com/?apiKey=1",
        "pricing_url": "https://www.alibabacloud.com/help/en/model-studio/developer-reference/qwen-vl-plus-api-pricing-details",
    },
    "gigachat": {
        "label": "GigaChat (Sber)",
        "api_key_label": "GigaChat Client Secret:",
        "default_model": "GigaChat",
        "api_key_url": "https://developers.sber.ru/studio/workspaces",
        "pricing_url": "https://developers.sber.ru/portal/products/gigachat-api",
    },
}
PROVIDER_KEYS = list(PROVIDERS.keys())


class AIServicesWidgets:
    """Container for AI services tab widgets."""

    def __init__(self, provider_combo: QComboBox, api_key_label: QLabel,
                 api_key_input: QLineEdit, api_key_help_label: QLabel,
                 model_input: QLineEdit, template_input: QPlainTextEdit):
        self.provider_combo = provider_combo
        self.api_key_label = api_key_label
        self.api_key_input = api_key_input
        self.api_key_help_label = api_key_help_label
        self.model_input = model_input
        self.template_input = template_input


def _build_api_key_help(provider_key: str) -> str:
    """Build HTML help text with API key and pricing links for the given provider."""
    info = PROVIDERS.get(provider_key, PROVIDERS["openai"])
    label = info["label"]
    key_url = info["api_key_url"]
    pricing_url = info["pricing_url"]
    return (
        f'Create an account at {label}. Each API call costs a small amount of money. '
        f'<a href="{key_url}">Get API key</a> | '
        f'<a href="{pricing_url}">Pricing</a>'
    )


_JINJA2_HELP = (
    "<b>Jinja2 syntax:</b><br>"
    "<code>{&#37; for card in cards &#37;}</code> ... "
    "<code>{&#37; endfor &#37;}</code><br>"
    "<code>{{ card.word }}</code>, <code>{{ card.definition }}</code>, etc.<br>"
    "<code>{&#37; if not loop.last &#37;}</code> ... "
    "<code>{&#37; endif &#37;}</code><br>"
    "<code>{{ loop.index }}</code> — current iteration number"
)


def _build_help_html() -> str:
    """Build template help HTML from CARD_FIELD_DESCRIPTIONS (single source)."""
    from ..problematic_cards import CARD_FIELD_DESCRIPTIONS

    field_lines = "".join(
        f"&nbsp;&nbsp;<code>card.{name}</code> — {desc}<br>"
        for name, desc in CARD_FIELD_DESCRIPTIONS.items()
    )
    return (
        "<b>Available variables:</b><br>"
        f"<code>cards</code> — list of card objects. Each card has:<br>{field_lines}<br>"
        + _JINJA2_HELP
    )


def _on_test_api(
    provider_combo: QComboBox,
    api_key_input: QLineEdit,
    model_input: QLineEdit,
    status_label: QLabel,
    test_btn: QPushButton,
) -> None:
    """Test API connectivity in background thread."""
    import threading
    import time

    from aqt import mw

    from ..story_service import test_api_connection

    provider = provider_combo.currentData()
    api_key = api_key_input.text().strip()
    model = model_input.text().strip()

    if not api_key:
        status_label.setStyleSheet("color: #dc3545;")
        status_label.setText("Error: API key is required")
        return

    # Disable button during test
    test_btn.setEnabled(False)
    status_label.setStyleSheet("color: #666;")
    status_label.setText("Testing API connection...")

    def _worker() -> None:
        start = time.time()

        config = {
            "llm": {
                "provider": provider,
                "api_key": api_key,
                "model": model,
                "max_tokens": 10
            }
        }

        response = test_api_connection(config)
        elapsed = time.time() - start

        def _finish() -> None:
            test_btn.setEnabled(True)
            if response is None:
                status_label.setStyleSheet("color: #dc3545;")
                status_label.setText("Error: Failed to get response from API")
            else:
                status_label.setStyleSheet("color: #28a745;")
                # Truncate response to first 50 chars to avoid UI overflow
                truncated = response[:50] + "..." if len(response) > 50 else response
                status_label.setText(f"Success! Response in {elapsed:.1f}s: {truncated}")

        mw.taskman.run_on_main(_finish)

    threading.Thread(target=_worker, daemon=True).start()


def _on_validate(template_input: QPlainTextEdit, status_label: QLabel) -> None:
    """Validate the template and update the status label."""
    from ..prompt_validator import validate_template

    text = template_input.toPlainText()
    result = validate_template(text)
    if not result.valid:
        line_info = f" (line {result.error_line})" if result.error_line else ""
        status_label.setStyleSheet("color: red")
        status_label.setText(f"Syntax error{line_info}: {result.error_message}")
    elif result.warnings:
        status_label.setStyleSheet("color: orange")
        status_label.setText("; ".join(result.warnings))
    else:
        status_label.setStyleSheet("color: green")
        status_label.setText("Template is valid")


def _on_improve(
    template_input: QPlainTextEdit,
    status_label: QLabel,
    validate_btn: QPushButton,
    improve_btn: QPushButton,
    provider_combo: QComboBox,
    api_key_input: QLineEdit,
    model_input: QLineEdit,
    config: dict,
) -> None:
    """Improve the template via LLM (threaded)."""
    import threading

    from aqt import mw

    text = template_input.toPlainText()
    current_llm_config = {
        "provider": provider_combo.currentData(),
        "api_key": api_key_input.text(),
        "model": model_input.text(),
        "max_tokens": config.get("llm", {}).get("max_tokens", 1000),
    }

    validate_btn.setEnabled(False)
    improve_btn.setEnabled(False)
    status_label.setStyleSheet("color: gray")
    status_label.setText("Improving...")

    def _worker() -> None:
        from ..prompt_enhancer import enhance_template
        improved, error = enhance_template(text, current_llm_config)

        def _finish() -> None:
            if error:
                status_label.setStyleSheet("color: red")
                status_label.setText(error)
            else:
                template_input.setPlainText(improved)
                status_label.setStyleSheet("color: green")
                status_label.setText("Template improved")
            validate_btn.setEnabled(True)
            improve_btn.setEnabled(True)

        mw.taskman.run_on_main(_finish)

    threading.Thread(target=_worker, daemon=True).start()


def _get_default_prompt_template() -> str:
    """Load the default prompt template from config.json, falling back to the constant."""
    from aqt import mw

    addon = mw.addonManager.addonFromModule(__name__)
    defaults = mw.addonManager.addonConfigDefaults(addon)
    if defaults is not None:
        return cast(str, defaults.get("llm", {}).get("prompt_template", DEFAULT_TEMPLATE))
    return DEFAULT_TEMPLATE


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

    api_key_help_label = QLabel(_build_api_key_help(current_provider))
    api_key_help_label.setOpenExternalLinks(True)
    api_key_help_label.setWordWrap(True)
    layout.addWidget(api_key_help_label)

    # Test API button and status
    test_row = QHBoxLayout()
    test_api_btn = QPushButton("Test API")
    test_status_label = QLabel("")
    test_row.addWidget(test_api_btn)
    test_row.addWidget(test_status_label)
    test_row.addStretch()
    layout.addLayout(test_row)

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

    # Button row: [Validate] [Improve My Prompt] [Reset Prompt]  status_label
    btn_row = QHBoxLayout()
    validate_btn = QPushButton("Validate")
    improve_btn = QPushButton("Improve My Prompt")
    reset_prompt_btn = QPushButton("Reset Prompt")
    template_status_label = QLabel("")
    btn_row.addWidget(validate_btn)
    btn_row.addWidget(improve_btn)
    btn_row.addWidget(reset_prompt_btn)
    btn_row.addWidget(template_status_label)
    btn_row.addStretch()
    layout.addLayout(btn_row)

    # Collapsible help text
    help_label = QLabel(_build_help_html())
    help_label.setWordWrap(True)
    help_label.setVisible(False)
    help_toggle_btn = QPushButton("Show template help")
    help_toggle_btn.setFlat(True)

    def _toggle_help() -> None:
        visible = not help_label.isVisible()
        help_label.setVisible(visible)
        help_toggle_btn.setText("Hide template help" if visible else "Show template help")

    help_toggle_btn.clicked.connect(_toggle_help)
    layout.addWidget(help_toggle_btn)
    layout.addWidget(help_label)

    validate_btn.clicked.connect(
        lambda: _on_validate(template_input, template_status_label))
    improve_btn.clicked.connect(
        lambda: _on_improve(
            template_input, template_status_label, validate_btn, improve_btn,
            provider_combo, api_key_input, model_input, config))
    reset_prompt_btn.clicked.connect(
        lambda: template_input.setPlainText(_get_default_prompt_template()))
    test_api_btn.clicked.connect(
        lambda: _on_test_api(
            provider_combo, api_key_input, model_input, test_status_label, test_api_btn))

    # Update label and default model when provider changes
    def on_provider_changed(index: int) -> None:
        provider_key = provider_combo.itemData(index)
        info = PROVIDERS.get(provider_key, PROVIDERS["openai"])
        api_key_label.setText(info["api_key_label"])
        api_key_help_label.setText(_build_api_key_help(provider_key))
        # Only swap model if current value is a known default (don't overwrite custom models)
        current_model = model_input.text()
        known_defaults = {p["default_model"] for p in PROVIDERS.values()}
        if current_model in known_defaults or current_model == "":
            model_input.setText(info["default_model"])

    provider_combo.currentIndexChanged.connect(on_provider_changed)

    widgets = AIServicesWidgets(provider_combo, api_key_label, api_key_input,
                                api_key_help_label, model_input, template_input)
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
