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
