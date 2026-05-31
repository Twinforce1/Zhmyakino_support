from __future__ import annotations
from sqlalchemy.orm import Session

from bot.db import Database, RelayMap


class EscalationService:
    def __init__(self, db: Database):
        self.db = db

    def open_relay(self, admin_msg_id: int, user_id: int) -> None:
        with Session(self.db.engine, expire_on_commit=False) as s:
            existing = s.get(RelayMap, admin_msg_id)
            if existing is None:
                s.add(RelayMap(admin_msg_id=admin_msg_id, user_id=user_id, active=True))
            else:
                existing.user_id = user_id
                existing.active = True
            s.commit()

    def user_for_admin_message(self, admin_msg_id: int) -> int | None:
        with Session(self.db.engine, expire_on_commit=False) as s:
            row = s.get(RelayMap, admin_msg_id)
            if row is None or not row.active:
                return None
            return row.user_id

    def close_relay(self, admin_msg_id: int) -> None:
        with Session(self.db.engine, expire_on_commit=False) as s:
            row = s.get(RelayMap, admin_msg_id)
            if row is not None:
                row.active = False
                s.commit()

    def format_for_admin(self, user_id: int, username: str | None, history: list) -> str:
        head = f"🆘 Эскалация от @{username or 'без_username'} (id {user_id}):\n\n"
        body = "\n".join(f"{m.role}: {m.text}" for m in history[-6:])
        return head + body + "\n\n↩️ Ответьте reply на это сообщение."
