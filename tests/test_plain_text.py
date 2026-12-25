import pytest

from interview_evidence.parsing import TranscriptError, parse_plain_text


def parse(source):
    return [(turn.speaker, turn.start_ms, turn.text) for turn in parse_plain_text(source)]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Candidate: I used Redis.", ("Candidate", None, "I used Redis.")),
        ("candidate: I used Redis.", ("candidate", None, "I used Redis.")),
        ("Speaker 1: I used Redis.", ("Speaker 1", None, "I used Redis.")),
        ("अनु: I used Redis.", ("अनु", None, "I used Redis.")),
        ("Asha de Example: Yes.", ("Asha de Example", None, "Yes.")),
        ("Asha (she/her): Yes.", ("Asha (she/her)", None, "Yes.")),
        ("Asha (Host) (01:05): Yes.", ("Asha (Host)", 65_000, "Yes.")),
        ("[00:01:05] Asha Example: I used Redis.", ("Asha Example", 65_000, "I used Redis.")),
        ("01:05 Asha: I used Redis.", ("Asha", 65_000, "I used Redis.")),
        ("(1:02:03.5) Asha: I used Redis.", ("Asha", 3_723_500, "I used Redis.")),
        ("Asha (01:05): I used Redis.", ("Asha", 65_000, "I used Redis.")),
        ("Asha [01:05] I used Redis.", ("Asha", 65_000, "I used Redis.")),
        ("Asha   01:05\nI used Redis.", ("Asha", 65_000, "I used Redis.")),
    ],
)
def test_supported_ways_to_start_a_turn(line, expected):
    assert parse(line) == [expected]


def test_other_lines_belong_to_the_turn_above():
    source = "Interviewer: How did you scale it?\r\nCandidate: Two steps.\r\n\r\nFirst, a cache."

    assert parse(source) == [
        ("Interviewer", None, "How did you scale it?"),
        ("Candidate", None, "Two steps.\n\nFirst, a cache."),
    ]


@pytest.mark.parametrize(
    "line",
    [
        "There were two options: a queue or a cron job.",
        "see https://example.com/docs",
        "https://example.com/docs",
        "10:30 worked for everyone.",
        "The ratio was 3:1 in the end.",
    ],
)
def test_speech_with_a_colon_does_not_start_a_turn(line):
    assert parse(f"Candidate: Let me explain.\n{line}") == [
        ("Candidate", None, f"Let me explain.\n{line}")
    ]


def test_labels_without_a_time_are_speech_when_most_turns_have_times():
    source = "[00:05] Candidate: I would compare them.\nRedis: fast, but in memory."

    assert parse(source) == [
        ("Candidate", 5_000, "I would compare them.\nRedis: fast, but in memory.")
    ]


@pytest.mark.parametrize(
    "source",
    [
        "[00:00] Asha: Why?\nRavi: Speed.\nAsha: And then?\nRavi: Cost.",
        "[00:00] Asha: Why?\n[00:02] Ravi: Speed.\nAsha: And then?\n[00:09] Ravi: Cost.",
        "[00:00] Interviewer: Why?\nCandidate: Speed.",
    ],
)
def test_an_answer_is_not_given_to_the_previous_speaker_when_times_are_missing(source):
    speakers = [turn.speaker for turn in parse_plain_text(source)]

    assert speakers == [line.split("] ")[-1].split(":")[0] for line in source.splitlines()]


def test_unknown_speakers_stay_unknown():
    source = "Recording started\n[00:01] Asha: Hello.\n[00:04] Hi there."

    assert parse(source) == [
        (None, None, "Recording started"),
        ("Asha", 1_000, "Hello."),
        (None, 4_000, "Hi there."),
    ]


def test_turns_without_words_are_dropped():
    assert parse("Asha:\nRavi: Hello.") == [("Ravi", None, "Hello.")]


@pytest.mark.parametrize("source", ["", "Good answers on SQL.\nWeak on caching."])
def test_text_without_speakers_is_rejected(source):
    with pytest.raises(TranscriptError, match="No speakers found"):
        parse(source)
