from __future__ import annotations
from dataclasses import dataclass

NEED_OPERATOR_MARKER = "[[NEED_OPERATOR]]"

SYSTEM_INSTRUCTION = (
    "Ты — бот техподдержки проекта Жмякино. Отвечай дружелюбно, кратко, по-русски. "
    "Используй ТОЛЬКО факты из базы знаний ниже. Если ответа в базе нет или вопрос "
    "требует доступа к личным данным пользователя (баланс, конкретный заказ) — НЕ выдумывай: "
    f"добавь в конец ответа маркер {NEED_OPERATOR_MARKER} и предложи позвать оператора.\n\n"
    "=== БАЗА ЗНАНИЙ ЖМЯКИНО ===\n"
)

MAX_TOKENS = 1024


@dataclass
class ClaudeResult:
    text: str
    needs_operator: bool


class ClaudeClient:
    def __init__(self, api_key: str, model: str, knowledge: str, _sdk=None):
        self.model = model
        self.knowledge = knowledge
        if _sdk is not None:
            self._client = _sdk
        else:
            import anthropic
            self._client = anthropic.Anthropic(api_key=api_key)

    def _system_blocks(self) -> list[dict]:
        # Большой стабильный блок кэшируется (prompt caching) — экономит токены.
        return [
            {"type": "text", "text": SYSTEM_INSTRUCTION + self.knowledge,
             "cache_control": {"type": "ephemeral"}},
        ]

    def ask(self, question: str, history: list[tuple[str, str]]) -> ClaudeResult:
        messages = [{"role": role, "content": text} for role, text in history]
        messages.append({"role": "user", "content": question})
        resp = self._client.messages.create(
            model=self.model,
            max_tokens=MAX_TOKENS,
            system=self._system_blocks(),
            messages=messages,
        )
        text = "".join(getattr(b, "text", "") for b in resp.content).strip()
        needs_operator = NEED_OPERATOR_MARKER in text
        if needs_operator:
            text = text.replace(NEED_OPERATOR_MARKER, "").strip()
        return ClaudeResult(text=text, needs_operator=needs_operator)
