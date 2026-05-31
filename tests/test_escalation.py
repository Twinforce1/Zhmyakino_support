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
