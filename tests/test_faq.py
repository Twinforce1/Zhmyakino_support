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
