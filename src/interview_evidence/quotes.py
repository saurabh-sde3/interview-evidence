import re

from interview_evidence.chunking import MAX_CHUNK_CHARS, Span, split_sentences

# Characters that models often swap when they copy text. Swapping them does not change a word.
SAME_CHARACTERS = ("'‘’", '"“”', "-‐‑–—")
WORD_CHARACTER = r"[\w+#]"


def find_quote(text: str, quote: str, within: Span) -> Span | None:
    """Where a quote is inside one part of a text, or None if it is not there.

    Spacing, letter case and the style of quotes and dashes may differ. The words may not. The
    result is a position, so what people read is always the transcript and never the model's copy.
    """
    quote = quote.strip()
    if not re.search(r"\w", quote):
        return None
    pattern = r"\s+".join("".join(map(character_pattern, word)) for word in quote.split())
    # Only whole words count. Otherwise "Java" would be found in "JavaScript".
    if re.match(WORD_CHARACTER, quote[0]):
        pattern = f"(?<!{WORD_CHARACTER}){pattern}"
    if re.match(WORD_CHARACTER, quote[-1]):
        pattern = f"{pattern}(?!{WORD_CHARACTER})"
    match = re.compile(pattern, re.IGNORECASE).search(text, *within)
    return match.span() if match else None


def character_pattern(character: str) -> str:
    for group in SAME_CHARACTERS:
        if character in group:
            return f"[{re.escape(group)}]"
    return re.escape(character)


def whole_sentences(text: str, span: Span) -> Span:
    """Widen a span to the full sentences it touches.

    "used Kafka" is a real quote from "I have never used Kafka", but it says the opposite.
    """
    start, end = span
    touched = [
        sentence
        for sentence in split_sentences(text, MAX_CHUNK_CHARS)
        if sentence[0] < end and sentence[1] > start
    ]
    return touched[0][0], touched[-1][1]
