import pytest

from interview_evidence.quotes import find_quote, whole_sentences

TEXT = (
    "I’ve never used Kafka.  We ran “RabbitMQ” – a\nmessage broker. My main language is JavaScript."
)


def found(quote, text=TEXT):
    span = find_quote(text, quote, (0, len(text)))
    return span and text[span[0] : span[1]]


@pytest.mark.parametrize(
    ("quote", "original"),
    [
        ("never used Kafka", "never used Kafka"),
        ("  i've NEVER used kafka. ", "I’ve never used Kafka."),
        ('We ran "RabbitMQ" - a message broker', "We ran “RabbitMQ” – a\nmessage broker"),
    ],
)
def test_a_real_quote_returns_the_words_of_the_transcript(quote, original):
    assert found(quote) == original


@pytest.mark.parametrize(
    "quote",
    [
        "I've used Kafka",  # A word was left out.
        "I've never used Kafka ... My main language is JavaScript.",  # Two parts were joined.
        "I am an expert in Kafka",  # Invented.
        "main language is Java",  # Only part of a word.
        ".*",  # Not a pattern.
        "",
        " . ",
    ],
)
def test_other_quotes_are_not_found(quote):
    assert found(quote) is None


def test_symbols_in_language_names_count():
    assert found("C", "I write C++ daily.") is None
    assert found("C++", "I write C++ daily.") == "C++"


def test_only_the_given_part_is_searched():
    text = "I used Redis. I used Redis."

    assert find_quote(text, "Redis", (14, 27)) == (21, 26)
    assert find_quote(text, "Redis", (0, 10)) is None


@pytest.mark.parametrize(
    ("quote", "sentences"),
    [
        ("used Kafka", "I’ve never used Kafka."),
        ("Kafka. We", "I’ve never used Kafka.  We ran “RabbitMQ” – a\nmessage broker."),
        ("My main language is JavaScript.", "My main language is JavaScript."),
    ],
)
def test_a_quote_is_widened_to_whole_sentences(quote, sentences):
    start, end = whole_sentences(TEXT, find_quote(TEXT, quote, (0, len(TEXT))))

    assert TEXT[start:end] == sentences


def test_a_wrapped_line_cannot_hide_a_word_that_changes_the_meaning():
    text = "I have never\nused Kafka."

    assert whole_sentences(text, find_quote(text, "used Kafka", (0, len(text)))) == (0, len(text))
