from app.sentiment import classify_sentiment, tag_characters


def test_positive():
    sentiment, score = classify_sentiment("I love this, absolutely amazing!")
    assert sentiment == "positive"
    assert score > 0


def test_negative():
    sentiment, score = classify_sentiment("Boring and disappointing, a waste of time.")
    assert sentiment == "negative"
    assert score < 0


def test_neutral():
    sentiment, score = classify_sentiment("Episode 3 is out now, watching tonight.")
    assert sentiment == "neutral"
    assert score == 0.0


def test_negation_flips_positive():
    sentiment, _ = classify_sentiment("This episode was not good at all.")
    assert sentiment == "negative"


def test_negation_flips_negative():
    sentiment, _ = classify_sentiment("It was not boring, actually quite fun.")
    assert sentiment == "positive"


def test_intensifier_increases_score():
    _, plain = classify_sentiment("good episode")
    _, strong = classify_sentiment("really good episode")
    assert strong > plain


class FakeCharacter:
    def __init__(self, cid, name, keywords):
        self.id = cid
        self.name = name
        self.keywords = keywords


def test_character_tagging_longest_match_wins():
    lead = FakeCharacter(1, "주인공", "the lead, lead")
    second = FakeCharacter(2, "서브 주인공", "the second lead, second lead")
    tagged = tag_characters("The second lead stole the show", [lead, second])
    assert [c.name for c in tagged] == ["서브 주인공"]


def test_character_tagging_multiple():
    lead = FakeCharacter(1, "주인공", "the lead")
    villain = FakeCharacter(3, "악역", "the villain")
    tagged = tag_characters("The lead versus the villain was great", [lead, villain])
    assert [c.name for c in tagged] == ["주인공", "악역"]
