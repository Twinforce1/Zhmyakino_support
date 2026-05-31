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
