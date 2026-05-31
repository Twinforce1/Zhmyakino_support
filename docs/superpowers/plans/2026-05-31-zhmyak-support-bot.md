# Бот техподдержки Жмякино — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Telegram-бот техподдержки Жмякино: гибрид FAQ + Claude, эскалация на оператора через админ-чат, тикеты в SQLite.

**Architecture:** aiogram (async, long polling) принимает сообщения → FAQ-слой даёт мгновенный ответ → промах уходит в Claude с базой знаний Жмякино (prompt caching) → неуверенность/просьба эскалирует диалог в админ-чат с двусторонним реле. Тикеты и история диалога хранятся в SQLite через SQLAlchemy. Без `ANTHROPIC_API_KEY` бот деградирует на FAQ + оператора.

**Tech Stack:** Python 3.12, aiogram 3.x, anthropic SDK, SQLAlchemy 2.x (SQLite), pytest, python-dotenv.

---

## Структура файлов

```
Бот техподдержки/
├── bot/
│   ├── __init__.py
│   ├── config.py          # чтение/валидация .env
│   ├── db.py              # SQLAlchemy models + engine/session (SQLite)
│   ├── faq.py             # база частых вопросов + матчинг
│   ├── knowledge.md       # база знаний Жмякино (system prompt для Claude)
│   ├── claude_client.py   # обёртка над Anthropic SDK + prompt caching
│   ├── tickets.py         # CRUD тикетов + статусы
│   ├── escalation.py      # реле «оператор ↔ пользователь»
│   └── bot.py             # точка входа: роутеры, хендлеры, кнопки, polling
├── tests/
│   ├── __init__.py
│   ├── test_config.py
│   ├── test_db.py
│   ├── test_faq.py
│   ├── test_claude_client.py
│   ├── test_tickets.py
│   └── test_escalation.py
├── .env.example
├── requirements.txt
├── README.md
└── docs/superpowers/...   # спека и план (уже есть)
```

Каждый файл — одна ответственность. `bot.py` только связывает модули и обрабатывает события Telegram; вся логика — в отдельных тестируемых модулях.

---

## Task 1: Скелет проекта и зависимости

**Files:**
- Create: `requirements.txt`
- Create: `bot/__init__.py` (пустой)
- Create: `tests/__init__.py` (пустой)

- [ ] **Step 1: Создать `requirements.txt`**

```
aiogram==3.13.1
anthropic==0.39.0
SQLAlchemy==2.0.36
python-dotenv==1.0.1
pytest==8.3.3
pytest-asyncio==0.24.0
```

- [ ] **Step 2: Создать пустые `bot/__init__.py` и `tests/__init__.py`**

Оба файла пустые (маркеры пакетов).

- [ ] **Step 3: Установить зависимости**

Run: `pip install -r requirements.txt`
Expected: успешная установка без ошибок.

- [ ] **Step 4: Создать `pytest.ini`**

```ini
[pytest]
asyncio_mode = auto
testpaths = tests
```

- [ ] **Step 5: Commit**

```bash
git add requirements.txt pytest.ini bot/__init__.py tests/__init__.py
git commit -m "chore: скелет проекта и зависимости"
```

---

## Task 2: Конфигурация (`config.py`)

**Files:**
- Create: `bot/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Написать падающий тест**

```python
# tests/test_config.py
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
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `pytest tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'bot.config'`.

- [ ] **Step 3: Реализовать `bot/config.py`**

```python
# bot/config.py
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
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `pytest tests/test_config.py -v`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add bot/config.py tests/test_config.py
git commit -m "feat: конфигурация бота с graceful degradation без Claude"
```

---

## Task 3: Хранилище (`db.py`)

**Files:**
- Create: `bot/db.py`
- Test: `tests/test_db.py`

- [ ] **Step 1: Написать падающий тест**

```python
# tests/test_db.py
from bot.db import Database, User, Ticket, Message


def make_db():
    return Database("sqlite:///:memory:")


def test_create_and_get_user():
    db = make_db()
    db.upsert_user(telegram_id=42, username="vova", role="player")
    user = db.get_user(42)
    assert user.username == "vova"
    assert user.role == "player"


def test_upsert_updates_role():
    db = make_db()
    db.upsert_user(telegram_id=42, username="vova", role=None)
    db.upsert_user(telegram_id=42, username="vova", role="agent")
    assert db.get_user(42).role == "agent"


def test_save_and_load_history():
    db = make_db()
    db.upsert_user(telegram_id=1, username="u", role=None)
    db.add_message(user_id=1, role="user", text="привет")
    db.add_message(user_id=1, role="assistant", text="здравствуйте")
    history = db.get_history(user_id=1, limit=10)
    assert [(m.role, m.text) for m in history] == [
        ("user", "привет"),
        ("assistant", "здравствуйте"),
    ]


def test_history_limit_returns_last_n_in_order():
    db = make_db()
    db.upsert_user(telegram_id=1, username="u", role=None)
    for i in range(5):
        db.add_message(user_id=1, role="user", text=f"m{i}")
    history = db.get_history(user_id=1, limit=2)
    assert [m.text for m in history] == ["m3", "m4"]
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `pytest tests/test_db.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'bot.db'`.

- [ ] **Step 3: Реализовать `bot/db.py`**

```python
# bot/db.py
from __future__ import annotations
from datetime import datetime, timezone

from sqlalchemy import (
    create_engine, String, Integer, DateTime, Text, Boolean, select, desc,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    telegram_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    role: Mapped[str] = mapped_column(String(16))  # user | assistant
    text: Mapped[str] = mapped_column(Text)
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Ticket(Base):
    __tablename__ = "tickets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    subject: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class RelayMap(Base):
    __tablename__ = "relay_map"
    admin_msg_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Database:
    def __init__(self, url: str = "sqlite:///support_bot.db"):
        self.engine = create_engine(url, future=True)
        Base.metadata.create_all(self.engine)

    def upsert_user(self, telegram_id: int, username: str | None, role: str | None) -> None:
        with Session(self.engine) as s:
            user = s.get(User, telegram_id)
            if user is None:
                user = User(telegram_id=telegram_id, username=username, role=role)
                s.add(user)
            else:
                user.username = username
                if role is not None:
                    user.role = role
            s.commit()

    def get_user(self, telegram_id: int) -> User | None:
        with Session(self.engine) as s:
            return s.get(User, telegram_id)

    def add_message(self, user_id: int, role: str, text: str) -> None:
        with Session(self.engine) as s:
            s.add(Message(user_id=user_id, role=role, text=text))
            s.commit()

    def get_history(self, user_id: int, limit: int = 10) -> list[Message]:
        with Session(self.engine) as s:
            stmt = (
                select(Message)
                .where(Message.user_id == user_id)
                .order_by(desc(Message.id))
                .limit(limit)
            )
            rows = list(s.scalars(stmt))
            rows.reverse()
            return rows
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `pytest tests/test_db.py -v`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add bot/db.py tests/test_db.py
git commit -m "feat: SQLite-хранилище (users, messages, tickets, relay_map)"
```

---

## Task 4: База знаний (`knowledge.md`)

**Files:**
- Create: `bot/knowledge.md`

- [ ] **Step 1: Собрать базу знаний из marketing-доков**

Скопировать суть из `../marketing/product-description.md` и `../marketing/product-readable.md`
в `bot/knowledge.md`. Включить разделы: что такое Жмякино, платформы и регистрация (Сбер ID,
телефон+SMS), игровой слой (питомец, уровни 1–10, мини-игры, ежедневки, пассивный доход,
стартовый бонус 25 000, «Чистый старт»), витрина (промокоды, корзина, «Мои покупки», QR,
3 способа валидации), лотереи (универсальные/тематические билеты, REGULAR/THEMATIC, Кубышка),
партнёрская программа (A0–A5, ЛТО/ТО1/КТО, компрессия, +4% за бизнес, резерв 2%, Jump Финанс,
вывод 15–25 числа, мин. 1000 ₽, нужна самозанятость/ИП), экономика 70/30. В конце —
явная инструкция: «Если данных нет в этой базе — честно скажи и предложи позвать оператора.
Не выдумывай цифры и условия».

- [ ] **Step 2: Проверить, что файл читается**

Run: `python -c "print(len(open('bot/knowledge.md', encoding='utf-8').read()))"`
Expected: положительное число (> 2000), без ошибок кодировки.

- [ ] **Step 3: Commit**

```bash
git add bot/knowledge.md
git commit -m "docs: база знаний Жмякино для системного промпта Claude"
```

---

## Task 5: FAQ-слой (`faq.py`)

**Files:**
- Create: `bot/faq.py`
- Test: `tests/test_faq.py`

- [ ] **Step 1: Написать падающий тест**

```python
# tests/test_faq.py
from bot.faq import normalize, match_faq, FAQ_ENTRIES


def test_normalize_lowercases_and_strips_punctuation():
    assert normalize("Как ВЫВЕСТИ деньги?!") == "как вывести деньги"


def test_match_returns_answer_for_known_question():
    answer = match_faq("Как вывести реферальные?")
    assert answer is not None
    assert "Jump" in answer or "1 000" in answer


def test_match_returns_none_for_unknown():
    assert match_faq("какая погода в москве") is None


def test_every_entry_has_required_fields():
    for e in FAQ_ENTRIES:
        assert e["keywords"] and e["answer"]
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `pytest tests/test_faq.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'bot.faq'`.

- [ ] **Step 3: Реализовать `bot/faq.py`**

```python
# bot/faq.py
from __future__ import annotations
import re

_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    text = text.lower()
    text = _PUNCT.sub("", text)
    text = _SPACE.sub(" ", text).strip()
    return text


# Каждая запись: keywords — список наборов; запись срабатывает, если ВСЕ слова
# хотя бы одного набора присутствуют в нормализованном вопросе.
FAQ_ENTRIES: list[dict] = [
    {
        "id": "withdraw",
        "role": "agent",
        "keywords": [["вывести", "реферальн"], ["вывод", "деньги"], ["вывод", "выплат"]],
        "answer": (
            "Вывод реферальных идёт через Jump Финанс с 15 по 25 число месяца. "
            "Минимум — 1 000 ₽. Нужна самозанятость или ИП с подходящими ОКВЭДами "
            "(самозанятость оформляется через Jump Работа). Выплата — раз в месяц."
        ),
    },
    {
        "id": "register",
        "role": "player",
        "keywords": [["как", "зарегистр"], ["регистрац"], ["вход", "аккаунт"]],
        "answer": (
            "Зарегистрироваться можно двумя способами: через Сбер ID (без ручного ввода "
            "и SMS) или по номеру телефона с подтверждением SMS-кодом."
        ),
    },
    {
        "id": "passive_income",
        "role": "player",
        "keywords": [["пассивн", "доход"], ["доход", "час"], ["копит", "монет"]],
        "answer": (
            "Пассивный доход копится в фоне до 6 часов. Его множитель зависит от "
            "состояния питомца: счастливый и здоровый Жмяк приносит больше монет в час."
        ),
    },
    {
        "id": "tickets_lottery",
        "role": "player",
        "keywords": [["лотере", "билет"], ["как", "билет"], ["где", "билет"]],
        "answer": (
            "Билеты бывают универсальные (общий баланс, для любой обычной лотереи) и "
            "тематические (привязаны к конкретной лотерее). Получить можно за задания, "
            "ежедневный вход, повышение уровня, приглашение друзей и покупки."
        ),
    },
    {
        "id": "business_promo",
        "role": "business",
        "keywords": [["как", "создать", "акци"], ["добавить", "промокод"], ["разместить", "скидк"]],
        "answer": (
            "Акция создаётся в кабинете бизнеса: название, описание, условия, изображения, "
            "цена, скидка, промокоды, география, срок. Жизненный цикл: черновик → модерация "
            "→ подписание → публикация → пауза → удаление. Промокод валидируется ручным "
            "сканированием QR, через API или отчётностью постфактум."
        ),
    },
    {
        "id": "operator",
        "role": None,
        "keywords": [["оператор"], ["живой", "человек"], ["поддержк", "связа"]],
        "answer": (
            "Чтобы связаться с живым оператором — нажмите кнопку «Позвать оператора» "
            "или отправьте команду /operator."
        ),
    },
]


def match_faq(text: str) -> str | None:
    norm = normalize(text)
    tokens = set(norm.split())
    for entry in FAQ_ENTRIES:
        for kw_set in entry["keywords"]:
            if all(any(tok.startswith(kw) for tok in tokens) for kw in kw_set):
                return entry["answer"]
    return None
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `pytest tests/test_faq.py -v`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add bot/faq.py tests/test_faq.py
git commit -m "feat: FAQ-слой с матчингом по ключевым словам"
```

---

## Task 6: Claude-клиент (`claude_client.py`)

**Files:**
- Create: `bot/claude_client.py`
- Test: `tests/test_claude_client.py`

- [ ] **Step 1: Написать падающий тест (Anthropic SDK мокается)**

```python
# tests/test_claude_client.py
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
    assert NEED_OPERATOR_MARKER not in result.text  # маркер вырезан из ответа юзеру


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
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `pytest tests/test_claude_client.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'bot.claude_client'`.

- [ ] **Step 3: Реализовать `bot/claude_client.py`**

```python
# bot/claude_client.py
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
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `pytest tests/test_claude_client.py -v`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add bot/claude_client.py tests/test_claude_client.py
git commit -m "feat: Claude-клиент с prompt caching и маркером эскалации"
```

---

## Task 7: Тикеты (`tickets.py`)

**Files:**
- Create: `bot/tickets.py`
- Test: `tests/test_tickets.py`

- [ ] **Step 1: Написать падающий тест**

```python
# tests/test_tickets.py
from bot.db import Database
from bot.tickets import TicketService


def make_service():
    db = Database("sqlite:///:memory:")
    db.upsert_user(telegram_id=7, username="u", role="player")
    return TicketService(db), db


def test_create_ticket_returns_number_and_open_status():
    svc, _ = make_service()
    ticket = svc.create(user_id=7, subject="Не пришли монеты", body="Купил промокод, монеты списались")
    assert ticket.id >= 1
    assert ticket.status == "open"


def test_list_user_tickets():
    svc, _ = make_service()
    svc.create(user_id=7, subject="A", body="a")
    svc.create(user_id=7, subject="B", body="b")
    tickets = svc.list_for_user(7)
    assert len(tickets) == 2


def test_close_ticket_sets_status():
    svc, _ = make_service()
    t = svc.create(user_id=7, subject="A", body="a")
    svc.close(t.id)
    assert svc.get(t.id).status == "closed"
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `pytest tests/test_tickets.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'bot.tickets'`.

- [ ] **Step 3: Реализовать `bot/tickets.py`**

```python
# bot/tickets.py
from __future__ import annotations
from sqlalchemy import select, desc
from sqlalchemy.orm import Session

from bot.db import Database, Ticket


class TicketService:
    def __init__(self, db: Database):
        self.db = db

    def create(self, user_id: int, subject: str, body: str) -> Ticket:
        with Session(self.db.engine) as s:
            ticket = Ticket(user_id=user_id, subject=subject, body=body, status="open")
            s.add(ticket)
            s.commit()
            s.refresh(ticket)
            s.expunge(ticket)
            return ticket

    def get(self, ticket_id: int) -> Ticket | None:
        with Session(self.db.engine) as s:
            t = s.get(Ticket, ticket_id)
            if t is not None:
                s.expunge(t)
            return t

    def list_for_user(self, user_id: int) -> list[Ticket]:
        with Session(self.db.engine) as s:
            stmt = select(Ticket).where(Ticket.user_id == user_id).order_by(desc(Ticket.id))
            rows = list(s.scalars(stmt))
            for r in rows:
                s.expunge(r)
            return rows

    def set_status(self, ticket_id: int, status: str) -> None:
        with Session(self.db.engine) as s:
            t = s.get(Ticket, ticket_id)
            if t is not None:
                t.status = status
                s.commit()

    def close(self, ticket_id: int) -> None:
        self.set_status(ticket_id, "closed")
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `pytest tests/test_tickets.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add bot/tickets.py tests/test_tickets.py
git commit -m "feat: сервис тикетов (создание, список, закрытие)"
```

---

## Task 8: Реле эскалации (`escalation.py`)

**Files:**
- Create: `bot/escalation.py`
- Test: `tests/test_escalation.py`

- [ ] **Step 1: Написать падающий тест**

```python
# tests/test_escalation.py
from bot.db import Database
from bot.escalation import EscalationService


def make_service():
    db = Database("sqlite:///:memory:")
    return EscalationService(db), db


def test_open_relay_maps_admin_message_to_user():
    svc, _ = make_service()
    svc.open_relay(admin_msg_id=555, user_id=7)
    assert svc.user_for_admin_message(555) == 7


def test_unknown_admin_message_returns_none():
    svc, _ = make_service()
    assert svc.user_for_admin_message(999) is None


def test_close_relay_deactivates_mapping():
    svc, _ = make_service()
    svc.open_relay(admin_msg_id=555, user_id=7)
    svc.close_relay(555)
    assert svc.user_for_admin_message(555) is None
```

- [ ] **Step 2: Запустить тест — убедиться, что падает**

Run: `pytest tests/test_escalation.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'bot.escalation'`.

- [ ] **Step 3: Реализовать `bot/escalation.py`**

```python
# bot/escalation.py
from __future__ import annotations
from sqlalchemy.orm import Session

from bot.db import Database, RelayMap


class EscalationService:
    def __init__(self, db: Database):
        self.db = db

    def open_relay(self, admin_msg_id: int, user_id: int) -> None:
        with Session(self.db.engine) as s:
            existing = s.get(RelayMap, admin_msg_id)
            if existing is None:
                s.add(RelayMap(admin_msg_id=admin_msg_id, user_id=user_id, active=True))
            else:
                existing.user_id = user_id
                existing.active = True
            s.commit()

    def user_for_admin_message(self, admin_msg_id: int) -> int | None:
        with Session(self.db.engine) as s:
            row = s.get(RelayMap, admin_msg_id)
            if row is None or not row.active:
                return None
            return row.user_id

    def close_relay(self, admin_msg_id: int) -> None:
        with Session(self.db.engine) as s:
            row = s.get(RelayMap, admin_msg_id)
            if row is not None:
                row.active = False
                s.commit()

    def format_for_admin(self, user_id: int, username: str | None, history: list) -> str:
        head = f"🆘 Эскалация от @{username or 'без_username'} (id {user_id}):\n\n"
        body = "\n".join(f"{m.role}: {m.text}" for m in history[-6:])
        return head + body + "\n\n↩️ Ответьте reply на это сообщение."
```

- [ ] **Step 4: Запустить тест — убедиться, что проходит**

Run: `pytest tests/test_escalation.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add bot/escalation.py tests/test_escalation.py
git commit -m "feat: реле эскалации оператор↔пользователь через relay_map"
```

---

## Task 9: Точка входа и хендлеры (`bot.py`)

**Files:**
- Create: `bot/bot.py`

Этот модуль связывает всё. Логика уже покрыта тестами в модулях; здесь — только проводка
aiogram, поэтому отдельные юнит-тесты не пишем (проверка — ручной прогон в Task 11).

- [ ] **Step 1: Реализовать `bot/bot.py`**

```python
# bot/bot.py
from __future__ import annotations
import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message as TgMessage, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery,
    ReplyKeyboardMarkup, KeyboardButton,
)

from bot.config import Config
from bot.db import Database
from bot.faq import match_faq
from bot.tickets import TicketService
from bot.escalation import EscalationService

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("zhmyak-support")

KNOWLEDGE_PATH = Path(__file__).parent / "knowledge.md"

ROLE_KB = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="Я игрок"), KeyboardButton(text="Я бизнес"),
               KeyboardButton(text="Я агент")]],
    resize_keyboard=True,
)
ROLE_MAP = {"я игрок": "player", "я бизнес": "business", "я агент": "agent"}


def operator_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📞 Позвать оператора", callback_data="operator")]
    ])


def build_dispatcher(cfg: Config, db: Database, claude, tickets: TicketService,
                     escalation: EscalationService) -> Dispatcher:
    dp = Dispatcher()

    @dp.message(CommandStart())
    async def start(m: TgMessage):
        db.upsert_user(m.from_user.id, m.from_user.username, role=None)
        await m.answer(
            "Привет! Я бот техподдержки Жмякино 🐾\n"
            "Задайте вопрос про игру, витрину, лотереи или партнёрскую программу. "
            "Сначала выберите, кто вы:",
            reply_markup=ROLE_KB,
        )

    @dp.message(Command("help"))
    async def help_cmd(m: TgMessage):
        await m.answer(
            "Команды:\n/start — начать\n/problem — создать тикет\n"
            "/status — статус тикетов\n/operator — позвать оператора"
        )

    @dp.message(Command("operator"))
    async def operator_cmd(m: TgMessage):
        await escalate(m)

    @dp.message(Command("status"))
    async def status_cmd(m: TgMessage):
        items = tickets.list_for_user(m.from_user.id)
        if not items:
            await m.answer("У вас нет тикетов.")
            return
        lines = [f"#{t.id} — {t.subject} — {t.status}" for t in items]
        await m.answer("Ваши тикеты:\n" + "\n".join(lines))

    @dp.message(Command("problem"))
    async def problem_cmd(m: TgMessage):
        text = m.text.replace("/problem", "", 1).strip()
        if not text:
            await m.answer("Опишите проблему так: /problem <текст>")
            return
        subject = text[:60]
        t = tickets.create(m.from_user.id, subject=subject, body=text)
        await m.answer(f"Тикет #{t.id} создан. Мы свяжемся с вами.")
        await bot_instance.send_message(
            cfg.admin_chat_id,
            f"🎫 Новый тикет #{t.id} от @{m.from_user.username or m.from_user.id}:\n{text}",
        )

    @dp.callback_query(F.data == "operator")
    async def operator_cb(c: CallbackQuery):
        await escalate(c.message, from_user=c.from_user)
        await c.answer()

    async def escalate(m: TgMessage, from_user=None):
        user = from_user or m.from_user
        db.upsert_user(user.id, user.username, role=None)
        history = db.get_history(user.id, limit=6)
        sent = await bot_instance.send_message(
            cfg.admin_chat_id,
            escalation.format_for_admin(user.id, user.username, history),
        )
        escalation.open_relay(sent.message_id, user.id)
        await bot_instance.send_message(user.id, "Передаю ваш вопрос оператору, ожидайте ответа 🙏")

    # Ответ оператора в админ-чате (reply на сообщение бота)
    @dp.message(F.chat.id == cfg.admin_chat_id, F.reply_to_message)
    async def admin_reply(m: TgMessage):
        target = escalation.user_for_admin_message(m.reply_to_message.message_id)
        if target is None:
            return
        if m.text and m.text.startswith("/close"):
            escalation.close_relay(m.reply_to_message.message_id)
            await bot_instance.send_message(target, "Оператор закрыл обращение. Спасибо!")
            await m.reply("Реле закрыто.")
            return
        await bot_instance.send_message(target, f"👤 Оператор: {m.text}")

    # Основной обработчик вопросов
    @dp.message(F.text)
    async def on_text(m: TgMessage):
        if m.chat.id == cfg.admin_chat_id:
            return
        low = m.text.strip().lower()
        if low in ROLE_MAP:
            db.upsert_user(m.from_user.id, m.from_user.username, role=ROLE_MAP[low])
            await m.answer("Принято! Задавайте вопрос.")
            return

        db.upsert_user(m.from_user.id, m.from_user.username, role=None)
        db.add_message(m.from_user.id, "user", m.text)

        faq_answer = match_faq(m.text)
        if faq_answer:
            db.add_message(m.from_user.id, "assistant", faq_answer)
            await m.answer(faq_answer, reply_markup=operator_kb())
            return

        if claude is None:
            await m.answer(
                "Пока не могу ответить на это автоматически. Нажмите кнопку, чтобы позвать оператора.",
                reply_markup=operator_kb(),
            )
            return

        try:
            history = [(mm.role, mm.text) for mm in db.get_history(m.from_user.id, limit=8)][:-1]
            result = claude.ask(m.text, history=history)
        except Exception:
            log.exception("Claude error")
            await m.answer("Секунду… не получилось обработать. Позвать оператора?",
                           reply_markup=operator_kb())
            return

        db.add_message(m.from_user.id, "assistant", result.text)
        if result.needs_operator:
            await m.answer(result.text + "\n\nХотите, я позову оператора?",
                           reply_markup=operator_kb())
        else:
            await m.answer(result.text, reply_markup=operator_kb())

    return dp


bot_instance: Bot | None = None


def main():
    global bot_instance
    cfg = Config.from_env()
    db = Database(f"sqlite:///{cfg.db_path}")

    claude = None
    if cfg.claude_enabled:
        from bot.claude_client import ClaudeClient
        knowledge = KNOWLEDGE_PATH.read_text(encoding="utf-8")
        claude = ClaudeClient(cfg.anthropic_api_key, cfg.model, knowledge)
    else:
        log.warning("ANTHROPIC_API_KEY не задан — работаю в режиме FAQ + оператор.")

    tickets = TicketService(db)
    escalation = EscalationService(db)

    bot_instance = Bot(cfg.bot_token)
    dp = build_dispatcher(cfg, db, claude, tickets, escalation)

    asyncio.run(dp.start_polling(bot_instance))


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Проверить, что модуль импортируется без ошибок**

Run: `python -c "import bot.bot"`
Expected: без ошибок импорта (бот не запускается, только импорт).

- [ ] **Step 3: Прогнать весь тест-сьют**

Run: `pytest -v`
Expected: все тесты из Task 2–8 проходят (PASS).

- [ ] **Step 4: Commit**

```bash
git add bot/bot.py
git commit -m "feat: aiogram-проводка: хендлеры, роли, FAQ→Claude, эскалация, тикеты"
```

---

## Task 10: Конфиг-шаблон и README

**Files:**
- Create: `.env.example`
- Create: `README.md`
- Create: `.gitignore`

- [ ] **Step 1: Создать `.env.example`**

```
BOT_TOKEN=
ANTHROPIC_API_KEY=
ADMIN_CHAT_ID=
MODEL=claude-haiku-4-5
PLATFORM=telegram
DB_PATH=support_bot.db
```

- [ ] **Step 2: Создать `.gitignore`**

```
.env
*.db
__pycache__/
*.pyc
.pytest_cache/
```

- [ ] **Step 3: Создать `README.md`**

Содержит: описание, установку (`pip install -r requirements.txt`), запуск
(`python -m bot.bot`), и пошаговую инструкцию получения ключей:
1. **BOT_TOKEN** — @BotFather → `/newbot`.
2. **ANTHROPIC_API_KEY** — console.anthropic.com → Settings → API Keys → пополнить баланс.
3. **ADMIN_CHAT_ID** — создать закрытую группу, добавить бота, узнать chat_id (через
   @getidsbot или логи). Описать режим деградации без Anthropic-ключа.

- [ ] **Step 4: Commit**

```bash
git add .env.example README.md .gitignore
git commit -m "docs: .env.example, .gitignore и README с инструкцией по ключам"
```

---

## Task 11: Ручная проверка (после получения ключей)

**Files:** нет (ручной прогон).

- [ ] **Step 1: Заполнить `.env`** реальными `BOT_TOKEN`, `ANTHROPIC_API_KEY`, `ADMIN_CHAT_ID`.

- [ ] **Step 2: Запустить бота**

Run: `python -m bot.bot`
Expected: лог `Start polling`, бот отвечает в Telegram.

- [ ] **Step 3: Проверить сценарии вручную**
- `/start` → выбор роли;
- FAQ-вопрос («как вывести реферальные?») → мгновенный ответ;
- свободный вопрос → ответ через Claude;
- кнопка «Позвать оператора» → сообщение прилетает в админ-чат, reply оператора доходит до юзера;
- `/problem текст` → тикет создан, виден в `/status`, уведомление в админ-чате;
- без `ANTHROPIC_API_KEY` → бот не падает, предлагает оператора.

- [ ] **Step 4: Финальный commit (если были правки)**

```bash
git add -A
git commit -m "chore: правки после ручной проверки"
```

---

## Self-Review (выполнено автором плана)

- **Покрытие спеки:** конфиг (Task 2), хранилище (Task 3), база знаний (Task 4),
  FAQ (Task 5), Claude+caching (Task 6), тикеты (Task 7), эскалация (Task 8),
  команды/кнопки/проводка (Task 9), README+ключи (Task 10), ручная проверка (Task 11).
  Graceful degradation без ключа — Task 2 (`claude_enabled`) + Task 9 (`claude is None`).
- **Плейсхолдеры:** нет — код приведён полностью в каждом шаге.
- **Согласованность типов:** `Database`, `ClaudeResult(text, needs_operator)`,
  `NEED_OPERATOR_MARKER`, `TicketService(create/get/list_for_user/close)`,
  `EscalationService(open_relay/user_for_admin_message/close_relay/format_for_admin)`
  используются единообразно во всех задачах.
