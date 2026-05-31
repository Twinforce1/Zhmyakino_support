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


def test_entry_ids_are_unique_except_intended():
    ids = [e["id"] for e in FAQ_ENTRIES]
    assert len(ids) == len(set(ids))


def test_what_is_zhmyakino_and_coins_do_not_collide():
    platform = match_faq("Что такое Жмякино?")
    coins = match_faq("Что такое жмяки?")
    assert platform is not None and "Web App" in platform
    assert coins is not None and "валюта" in coins
    assert platform != coins


def test_player_topics_match():
    assert match_faq("Как работает пассивный доход?") is not None
    assert "6 часов" in match_faq("Как работает пассивный доход?")
    assert "10 уровней" in match_faq("Сколько уровней у героя?")
    assert match_faq("Что такое чистый старт?") is not None


def test_lottery_and_kubyshka_match():
    assert "тематическ" in match_faq("Какие бывают билеты?")
    assert match_faq("Что такое кубышка?") is not None


def test_agent_topics_match():
    assert match_faq("Что значит статус A5?") is not None
    assert match_faq("Что такое ЛТО?") is not None
    assert match_faq("Как работает компрессия?") is not None
    assert match_faq("Нужна ли самозанятость для вывода?") is not None


def test_business_topics_match():
    assert match_faq("Как создать акцию?") is not None
    assert match_faq("Как подтвердить промокод?") is not None


def test_unknown_still_returns_none():
    assert match_faq("какая погода в москве") is None
    assert match_faq("расскажи анекдот про кота") is None
