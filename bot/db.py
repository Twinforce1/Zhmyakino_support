from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    create_engine, Column, String, Integer, DateTime, Text, Boolean,
    select, desc,
)
from sqlalchemy.orm import DeclarativeBase, Session


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    telegram_id = Column(Integer, primary_key=True)
    username = Column(String(255), nullable=True)
    role = Column(String(32), nullable=True)
    created_at = Column(DateTime, default=_now)


class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, index=True)
    role = Column(String(16))  # user | assistant
    text = Column(Text)
    ts = Column(DateTime, default=_now)


class Ticket(Base):
    __tablename__ = "tickets"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, index=True)
    subject = Column(String(255))
    body = Column(Text)
    status = Column(String(16), default="open")
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


class RelayMap(Base):
    __tablename__ = "relay_map"
    admin_msg_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, index=True)
    active = Column(Boolean, default=True)


class Database:
    def __init__(self, url: str = "sqlite:///support_bot.db"):
        self.engine = create_engine(url, future=True)
        Base.metadata.create_all(self.engine)

    def upsert_user(self, telegram_id: int, username: Optional[str], role: Optional[str]) -> None:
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

    def get_user(self, telegram_id: int) -> Optional[User]:
        with Session(self.engine, expire_on_commit=False) as s:
            return s.get(User, telegram_id)

    def add_message(self, user_id: int, role: str, text: str) -> None:
        with Session(self.engine) as s:
            s.add(Message(user_id=user_id, role=role, text=text))
            s.commit()

    def get_history(self, user_id: int, limit: int = 10) -> list:
        with Session(self.engine, expire_on_commit=False) as s:
            stmt = (
                select(Message)
                .where(Message.user_id == user_id)
                .order_by(desc(Message.id))
                .limit(limit)
            )
            rows = list(s.scalars(stmt))
            rows.reverse()
            return rows
