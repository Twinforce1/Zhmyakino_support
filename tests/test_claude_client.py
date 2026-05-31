from bot.claude_client import ClaudeClient, NEED_OPERATOR_MARKER


class FakeContent:
    def __init__(self, text): self.text = text


class FakeResponse:
    def __init__(self, text): self.content = [FakeContent(text)]


class FakeMessages:
    def __init__(self, text): self._text = text; self.last_kwargs = None
    def create(self, **kwargs):
        self.last_kwargs = kwargs
        return FakeResponse(self._text)


class FakeAnthropic:
    def __init__(self, text="Здравствуйте! Жмяки — это игровая валюта."):
        self.messages = FakeMessages(text)


def test_ask_returns_text_and_not_unsure():
    fake = FakeAnthropic()
    client = ClaudeClient(api_key="x", model="m", knowledge="БАЗА", _sdk=fake)
    result = client.ask("что такое жмяки", history=[])
    assert "игровая валюта" in result.text
    assert result.needs_operator is False


def test_ask_detects_operator_marker():
    fake = FakeAnthropic(text=f"Не знаю точно. {NEED_OPERATOR_MARKER}")
    client = ClaudeClient(api_key="x", model="m", knowledge="БАЗА", _sdk=fake)
    result = client.ask("сложный вопрос", history=[])
    assert result.needs_operator is True
    assert NEED_OPERATOR_MARKER not in result.text


def test_system_prompt_uses_prompt_caching():
    fake = FakeAnthropic()
    client = ClaudeClient(api_key="x", model="m", knowledge="БАЗА ЗНАНИЙ", _sdk=fake)
    client.ask("вопрос", history=[])
    system = fake.messages.last_kwargs["system"]
    assert any("cache_control" in block for block in [str(b) for b in system])
    assert any("БАЗА ЗНАНИЙ" in str(b) for b in system)


def test_history_is_passed_as_messages():
    fake = FakeAnthropic()
    client = ClaudeClient(api_key="x", model="m", knowledge="K", _sdk=fake)
    history = [("user", "привет"), ("assistant", "здравствуйте")]
    client.ask("новый вопрос", history=history)
    msgs = fake.messages.last_kwargs["messages"]
    assert msgs[0] == {"role": "user", "content": "привет"}
    assert msgs[-1] == {"role": "user", "content": "новый вопрос"}
