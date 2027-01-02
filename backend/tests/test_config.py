import importlib

from app import config


def _clean_env(monkeypatch):
    for name in ("MODEL_PROVIDER", "MODEL_NAME", "OLLAMA_MODEL", "OLLAMA_BASE_URL", "GEMINI_MODEL"):
        monkeypatch.delenv(name, raising=False)


def test_defaults_to_ollama_with_qwen25_05b(monkeypatch):
    _clean_env(monkeypatch)
    settings = config.Settings.from_env()
    assert settings.model_provider == "ollama"
    assert settings.model_name == "qwen2.5:0.5b"
    assert settings.ollama_base_url == config.DEFAULT_OLLAMA_BASE_URL


def test_selects_gemini_provider_and_model(monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.setenv("MODEL_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    settings = config.Settings.from_env()
    assert settings.model_provider == "gemini"
    assert settings.model_name == "gemini-2.5-flash"
    assert settings.gemini_model == "gemini-2.5-flash"


def test_model_name_and_ollama_base_url_overrides(monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.setenv("MODEL_NAME", "llama3.2:1b")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama.local:11434/v1")
    settings = config.Settings.from_env()
    assert settings.model_provider == "ollama"
    assert settings.model_name == "llama3.2:1b"
    assert settings.ollama_base_url == "http://ollama.local:11434/v1"


def test_invalid_provider_falls_back_to_ollama(monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.setenv("MODEL_PROVIDER", "unknown")
    settings = config.Settings.from_env()
    assert settings.model_provider == "ollama"
    assert settings.model_name == "qwen2.5:0.5b"


def test_build_model_uses_configured_provider(monkeypatch):
    _clean_env(monkeypatch)
    monkeypatch.setenv("MODEL_PROVIDER", "gemini")
    monkeypatch.setattr(config, "settings", config.Settings.from_env())

    from pydantic_ai.models.google import GoogleModel

    from app import agent

    importlib.reload(agent)
    assert isinstance(agent.agent.model, GoogleModel)

    _clean_env(monkeypatch)
    monkeypatch.setattr(config, "settings", config.Settings.from_env())
    importlib.reload(agent)
    from pydantic_ai.models.ollama import OllamaModel

    assert isinstance(agent.agent.model, OllamaModel)
    assert agent.agent.model.model_name == "qwen2.5:0.5b"
