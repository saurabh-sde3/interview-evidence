import re

TIMESTAMP = r"(?:\d{1,2}:)?[0-5]?\d:[0-5]\d(?:[.,]\d{1,3})?"

# "Two options: ..." is a sentence, not a speaker, so names need capitals. These roles don't.
ROLES = {"interviewer", "candidate", "interviewee", "recruiter", "panelist", "speaker"}
# Lowercase words that are part of many surnames, as in "Example de Souza".
NAME_PARTICLES = {"al", "bin", "da", "de", "del", "den", "der", "di", "la", "van", "von"}
MAX_NAME_WORDS = 5


class TranscriptError(ValueError):
    """The transcript cannot be read. The message is safe to show to the user."""


def to_ms(timestamp: str) -> int:
    clock, _, fraction = timestamp.replace(",", ".").partition(".")
    seconds = 0
    for part in clock.split(":"):
        seconds = seconds * 60 + int(part)
    return seconds * 1000 + int(fraction.ljust(3, "0"))


def is_role(label: str) -> bool:
    """True for "Candidate", "interviewer 2" and similar."""
    role, *rest = label.lower().split()
    return role in ROLES and all(word.isdigit() for word in rest)


def is_speaker_name(label: str) -> bool:
    words = label.split()
    if not 1 <= len(words) <= MAX_NAME_WORDS:
        return False
    if is_role(label):
        return True
    # Checking for lowercase, not uppercase, also accepts scripts without letter case.
    return words[0][0].isalpha() and not any(
        word[0].islower() and word not in NAME_PARTICLES for word in words
    )


def split_speaker(line: str) -> tuple[str | None, str]:
    """Split "Name: words" into the name and the words."""
    match = re.match(r"\s*([^:\n]{1,60}?)\s*:(?:\s+|$)(.*)", line)
    if match and is_speaker_name(match[1]):
        return match[1], match[2]
    return None, line
