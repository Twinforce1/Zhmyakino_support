from __future__ import annotations
import os
from dataclasses import dataclass

DEFAULT_MODEL = "claude-haiku-4-5"


class ConfigError(Exception):
    pass


@dataclass
class Config:
    bot_token: str
    admin_chat_id: int
    anthropic_api_key: str | None = None
    model: str = DEFAULT_MODEL
    platform: str = "telegram"
    db_path: str = "support_bot.db"

    @property
    def claude_enabled(self) -> bool:
        return bool(self.anthropic_api_key)

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Config":
        env = env if env is not None else dict(os.environ)
        token = env.get("BOT_TOKEN")
        if not token:
            raise ConfigError("BOT_TOKEN не задан в .env")
        chat_id = env.get("ADMIN_CHAT_ID")
        if not chat_id:
            raise ConfigError("ADMIN_CHAT_ID не задан в .env")
        try:
            chat_id_int = int(chat_id)
        except ValueError as e:
            raise ConfigError("ADMIN_CHAT_ID должен быть числом") from e
        return cls(
            bot_token=token,
            admin_chat_id=chat_id_int,
            anthropic_api_key=env.get("ANTHROPIC_API_KEY") or None,
            model=env.get("MODEL") or DEFAULT_MODEL,
            platform=env.get("PLATFORM") or "telegram",
            db_path=env.get("DB_PATH") or "support_bot.db",
        )
