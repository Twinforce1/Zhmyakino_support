import pytest
from bot.config import Config, ConfigError


def test_loads_from_env_dict():
    cfg = Config.from_env({
        "BOT_TOKEN": "123:abc",
        "ANTHROPIC_API_KEY": "sk-ant-xxx",
        "ADMIN_CHAT_ID": "-1001234567890",
        "MODEL": "claude-haiku-4-5",
    })
    assert cfg.bot_token == "123:abc"
    assert cfg.anthropic_api_key == "sk-ant-xxx"
    assert cfg.admin_chat_id == -1001234567890
    assert cfg.model == "claude-haiku-4-5"


def test_missing_bot_token_raises():
    with pytest.raises(ConfigError):
        Config.from_env({"ADMIN_CHAT_ID": "-100"})


def test_missing_anthropic_key_is_allowed_degraded():
    cfg = Config.from_env({"BOT_TOKEN": "t", "ADMIN_CHAT_ID": "-100"})
    assert cfg.anthropic_api_key is None
    assert cfg.claude_enabled is False


def test_default_model_is_haiku():
    cfg = Config.from_env({"BOT_TOKEN": "t", "ADMIN_CHAT_ID": "-100"})
    assert cfg.model == "claude-haiku-4-5"
