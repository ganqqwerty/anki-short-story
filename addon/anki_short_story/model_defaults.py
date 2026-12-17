"""Default model IDs for direct story generation; saved model IDs take priority."""

DEFAULT_MODELS = {
    "openai": "gpt-6-luna",
    "gemini": "gemini-3.5-flash-lite",
    "anthropic": "claude-sonnet-5-5",
    "grok": "grok-4.7",
    "deepseek": "deepseek-flash",
    "qwen": "qwen3.7-plus",
    "gigachat": "GigaChat-2",
    "local": "local",
}

ALTERNATIVE_MODELS = {
    "openai": ["gpt-6.2-sol", "gpt-6.3-astra"],
    "gemini": ["gemini-3.8-flash"],
    "anthropic": ["claude-haiku-5-5", "claude-opus-5-5", "claude-fable-5-2"],
    "deepseek": ["deepseek-v4-pro"],
    "qwen": ["qwen3.8-flash"],
    "gigachat": ["GigaChat-2-Pro", "GigaChat-2-Max"],
}
