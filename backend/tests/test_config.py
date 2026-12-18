from app import config
from app.config import resolve_demo_mode


def test_resolve_demo_mode_explicit_flag():
    assert resolve_demo_mode("1", "sk-test") is True
    assert resolve_demo_mode("true", "sk-test") is True
    assert resolve_demo_mode("0", "sk-test") is False
    assert resolve_demo_mode(None, "sk-test") is False


def test_resolve_demo_mode_auto_without_api_key():
    assert resolve_demo_mode("0", "") is True
    assert resolve_demo_mode(None, "") is True
    assert resolve_demo_mode("0", "   ") is True


def test_default_config_values_are_valid():
    assert isinstance(config.DEMO_MODE, bool)
    assert config.CORS_ORIGINS
    assert config.LLM_MODEL
    assert config.MAX_UPLOAD_MB > 0
