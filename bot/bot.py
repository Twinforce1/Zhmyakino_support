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
MAX_INPUT_CHARS = 4000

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
        if not m.text:
            await bot_instance.send_message(
                target, "👤 Оператор прислал вложение — откройте чат поддержки, чтобы посмотреть."
            )
            return
        await bot_instance.send_message(target, f"👤 Оператор: {m.text}")

    @dp.message(F.chat.id == cfg.admin_chat_id, Command("close"))
    async def admin_close_ticket(m: TgMessage):
        parts = (m.text or "").split()
        if len(parts) < 2 or not parts[1].lstrip("#").isdigit():
            await m.reply("Использование: /close <номер тикета>")
            return
        ticket_id = int(parts[1].lstrip("#"))
        ticket = tickets.get(ticket_id)
        if ticket is None:
            await m.reply(f"Тикет #{ticket_id} не найден.")
            return
        tickets.close(ticket_id)
        await bot_instance.send_message(ticket.user_id, f"Ваш тикет #{ticket_id} закрыт. Спасибо!")
        await m.reply(f"Тикет #{ticket_id} закрыт.")

    @dp.message(F.text)
    async def on_text(m: TgMessage):
        if m.chat.id == cfg.admin_chat_id:
            return
        text = m.text[:MAX_INPUT_CHARS]
        low = text.strip().lower()
        if low in ROLE_MAP:
            db.upsert_user(m.from_user.id, m.from_user.username, role=ROLE_MAP[low])
            await m.answer("Принято! Задавайте вопрос.")
            return

        db.upsert_user(m.from_user.id, m.from_user.username, role=None)
        db.add_message(m.from_user.id, "user", text)

        faq_answer = match_faq(text)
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
            result = claude.ask(text, history=history)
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
    import sys
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    from dotenv import load_dotenv
    load_dotenv(override=True)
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
