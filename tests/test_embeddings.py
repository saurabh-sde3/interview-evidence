import math

import pytest

from interview_evidence.embeddings import EMBEDDING_DIMENSIONS, FakeEmbedder


def similarity(first, second):
    a, b = FakeEmbedder().embed([first, second])
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_texts_that_share_words_are_closer():
    skill = "Database indexes and query plans"

    related = similarity(skill, "I read the query plans and added two indexes.")
    unrelated = similarity(skill, "I led a team of four people.")

    assert related > 0.4
    assert unrelated < 0.1


def test_common_words_and_letter_case_do_not_count():
    assert similarity("What did you do with the REDIS?", "redis") == pytest.approx(1)


def test_symbols_in_language_names_are_kept():
    assert similarity("C++", "C#") == pytest.approx(0)


@pytest.mark.parametrize("text", ["Redis", "Redis redis SQL", "it is what it is", "...", ""])
def test_every_text_gets_a_unit_vector(text):
    [vector] = FakeEmbedder().embed([text])

    assert len(vector) == EMBEDDING_DIMENSIONS
    assert math.hypot(*vector) == pytest.approx(1)


def test_vectors_stay_the_same_between_releases():
    # If this fails, stored vectors no longer match new ones. Change the model name as well.
    [vector] = FakeEmbedder().embed(["redis"])

    assert vector.index(1.0) == 473
