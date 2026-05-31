from __future__ import annotations
from sqlalchemy import select, desc
from sqlalchemy.orm import Session

from bot.db import Database, Ticket


class TicketService:
    def __init__(self, db: Database):
        self.db = db

    def create(self, user_id: int, subject: str, body: str) -> Ticket:
        with Session(self.db.engine, expire_on_commit=False) as s:
            ticket = Ticket(user_id=user_id, subject=subject, body=body, status="open")
            s.add(ticket)
            s.commit()
            s.refresh(ticket)
            s.expunge(ticket)
            return ticket

    def get(self, ticket_id: int) -> Ticket | None:
        with Session(self.db.engine, expire_on_commit=False) as s:
            t = s.get(Ticket, ticket_id)
            if t is not None:
                s.expunge(t)
            return t

    def list_for_user(self, user_id: int) -> list[Ticket]:
        with Session(self.db.engine, expire_on_commit=False) as s:
            stmt = select(Ticket).where(Ticket.user_id == user_id).order_by(desc(Ticket.id))
            rows = list(s.scalars(stmt))
            for r in rows:
                s.expunge(r)
            return rows

    def set_status(self, ticket_id: int, status: str) -> None:
        with Session(self.db.engine, expire_on_commit=False) as s:
            t = s.get(Ticket, ticket_id)
            if t is not None:
                t.status = status
                s.commit()

    def close(self, ticket_id: int) -> None:
        self.set_status(ticket_id, "closed")
