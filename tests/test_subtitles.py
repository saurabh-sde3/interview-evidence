import pytest

from interview_evidence.parsing import TranscriptError, parse_srt, parse_vtt


def rows(turns):
    return [(turn.speaker, turn.start_ms, turn.end_ms, turn.text) for turn in turns]


def test_vtt_with_voice_tags():
    source = """WEBVTT - Backend round

STYLE
::cue { color: white }

NOTE This is a comment

intro
00:00.000 --> 00:02.500 align:start
<v Asha Example>Why did you
pick Redis?</v>

00:00:02.500 --> 00:00:04.000
<v.loud Ravi>It was &lt;fast&gt; &amp; simple,

01:00:04.000 --> 01:00:06.000
<v Ravi>and we <i>already</i> ran it.
"""
    assert rows(parse_vtt(source)) == [
        ("Asha Example", 0, 2_500, "Why did you pick Redis?"),
        ("Ravi", 2_500, 3_606_000, "It was <fast> & simple, and we already ran it."),
    ]


def test_srt_with_names_in_the_text():
    source = (
        "1\r\n00:00:01,000 --> 00:00:03,000\r\nInterviewer: Any trade-offs?\r\n\r\n"
        "2\r\n00:00:03,000 --> 00:00:05,000\r\nCandidate: We used a List<int>\r\n\r\n\r\n"
        "3\r\n00:00:05,000 --> 00:00:07,000\r\nCandidate: <b>instead</b> of a &lt; map.\r\n"
    )
    assert rows(parse_srt(source)) == [
        ("Interviewer", 1_000, 3_000, "Any trade-offs?"),
        ("Candidate", 3_000, 7_000, "We used a List<int> instead of a &lt; map."),
    ]


def test_two_speakers_in_one_cue():
    voices = "WEBVTT\n\n00:01.000 --> 00:02.000\n<v Asha>Ready?</v> <v Ravi>Yes.</v>"
    names = "1\n00:00:01,000 --> 00:00:02,000\nAsha: Ready?\nRavi: Yes."
    expected = [("Asha", 1_000, 2_000, "Ready?"), ("Ravi", 1_000, 2_000, "Yes.")]

    assert rows(parse_vtt(voices)) == expected
    assert rows(parse_srt(names)) == expected


def test_labels_are_speech_when_the_file_has_voice_tags():
    source = "WEBVTT\n\n00:01.000 --> 00:02.000\n<v Ravi>Redis: fast, but in memory."

    assert rows(parse_vtt(source)) == [("Ravi", 1_000, 2_000, "Redis: fast, but in memory.")]


def test_formatting_around_a_name_does_not_hide_the_speaker():
    source = "1\n00:00:01,000 --> 00:00:02,000\n<i>Ravi: Yes.</i>"

    assert rows(parse_srt(source)) == [("Ravi", 1_000, 2_000, "Yes.")]


def test_first_cue_is_kept_when_the_line_after_the_header_is_missing():
    source = "WEBVTT\n00:01.000 --> 00:02.000\n<v Ravi>Yes."

    assert rows(parse_vtt(source)) == [("Ravi", 1_000, 2_000, "Yes.")]


def test_cues_without_a_speaker_are_not_joined():
    source = "00:00:01,000 --> 00:00:02,000\nWhy\nRedis?\n\n00:00:02,000 --> 00:00:03,000\nSpeed."

    assert rows(parse_srt(source)) == [
        (None, 1_000, 2_000, "Why Redis?"),
        (None, 2_000, 3_000, "Speed."),
    ]


@pytest.mark.parametrize(
    ("parse", "source", "message"),
    [
        (parse_vtt, "", "empty"),
        (parse_vtt, "00:01.000 --> 00:02.000\nHello", "must start with WEBVTT"),
        (parse_vtt, "WEBVTT", "no spoken text"),
        (parse_srt, "1\n00:00:01,000 --> 00:00:02,000\nHi\n\nlost words", "Line 5: expected a cue"),
        (parse_srt, "1\n00:00:03,000 --> 00:00:02,000\nHi", "Line 2: the cue ends before"),
    ],
)
def test_broken_files_are_rejected_with_a_reason(parse, source, message):
    with pytest.raises(TranscriptError, match=message):
        parse(source)
