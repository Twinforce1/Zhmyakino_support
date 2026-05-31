# Бот техподдержки Жмякино

Telegram-бот техподдержки для проекта **Жмякино**. Отвечает на вопросы игроков, бизнес-партнёров и агентов, опираясь на базу знаний о проекте и Claude, эскалирует сложные случаи на живого оператора и заводит тикеты.

## Как работает

```
Пользователь → Telegram → бот
  1. FAQ-слой      — мгновенные ответы на частые вопросы (бесплатно)
  2. Claude-слой   — остальное, с базой знаний Жмякино в системном промпте (prompt caching)
  3. Эскалация     — кнопка «Позвать оператора» → диалог летит в админ-чат, reply оператора возвращается юзеру
  4. Тикеты        — /problem создаёт обращение, /status показывает статус
```

Если `ANTHROPIC_API_KEY` не задан — бот не падает: работает на FAQ и сразу предлагает оператора (graceful degradation).

## Требования

- **Python 3.12** для запуска бота (на 3.14 пока нет готовых колёс для `aiogram`/`anthropic`).
- Зависимости — в `requirements.txt`.

## Установка

```bash
cd "Бот техподдержки"
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

pip install -r requirements.txt
```

## Настройка (.env)

Скопируйте `.env.example` в `.env` и заполните:

```
BOT_TOKEN=            # токен Telegram-бота
ANTHROPIC_API_KEY=    # ключ Anthropic (можно оставить пустым — режим FAQ+оператор)
ADMIN_CHAT_ID=        # id закрытой группы операторов
MODEL=claude-haiku-4-5
PLATFORM=telegram
DB_PATH=support_bot.db
```

### Где взять ключи

**1. `BOT_TOKEN` (Telegram)**
1. Откройте [@BotFather](https://t.me/BotFather) в Telegram.
2. `/newbot` → задайте имя и username бота.
3. BotFather пришлёт токен вида `123456:ABC-DEF...` — это `BOT_TOKEN`.

**2. `ANTHROPIC_API_KEY` (Claude)**
1. Зайдите на [console.anthropic.com](https://console.anthropic.com).
2. Settings → API Keys → Create Key.
3. Пополните баланс (Billing) — без баланса запросы не пройдут.
4. Модель по умолчанию — `claude-haiku-4-5` (дёшево и быстро). Для более сложных ответов можно поставить Sonnet в `MODEL`.
5. Ключ можно оставить пустым: тогда бот работает только на FAQ и предлагает оператора.

**3. `ADMIN_CHAT_ID` (чат операторов)**
1. Создайте закрытую группу в Telegram, добавьте туда вашего бота.
2. Дайте боту право читать сообщения (для групп — отключите Privacy Mode у BotFather: `/setprivacy` → Disable).
3. Узнайте id группы: добавьте в неё [@getidsbot](https://t.me/getidsbot) или посмотрите id в логах бота. Для супергрупп id начинается с `-100`.
4. Впишите это число в `ADMIN_CHAT_ID`.

## Запуск

```bash
python -m bot.bot
```

В логе появится старт polling, и бот начнёт отвечать в Telegram.

## Команды бота

**Пользователь:**
- `/start` — приветствие и выбор роли (игрок / бизнес / агент)
- `/help` — список команд
- `/problem <текст>` — создать тикет
- `/status` — статусы своих тикетов
- `/operator` — позвать живого оператора

**Админ-чат:**
- `reply` на сообщение бота → ответ уходит пользователю
- `reply` с текстом `/close` → закрыть обращение (реле завершается)

## Тесты

```bash
python -m pytest -q
```

Покрыты модули: `config`, `db`, `faq`, `claude_client` (Anthropic SDK замокан), `tickets`, `escalation`. Модуль `bot.py` — тонкая проводка aiogram, проверяется ручным прогоном.

## Структура

```
bot/
  config.py          конфигурация (.env)
  db.py              SQLite (users, messages, tickets, relay_map)
  faq.py             FAQ-матчинг
  knowledge.md       база знаний Жмякино (системный промпт Claude)
  claude_client.py   Anthropic SDK + prompt caching + маркер эскалации
  tickets.py         тикеты со статусами
  escalation.py      реле оператор↔пользователь
  bot.py             точка входа: хендлеры, кнопки, команды, polling
tests/               юнит-тесты
docs/superpowers/    спецификация и план реализации
```
