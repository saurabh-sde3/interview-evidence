import hashlib
import math
import re
from collections import Counter
from collections.abc import Sequence
from typing import Protocol

# Fixed because the database column has a fixed size. Every provider must return this many numbers.
EMBEDDING_DIMENSIONS = 1024

# Keeps names like "C++" and "C#" whole.
WORD = re.compile(r"[\w+#]+")
# fmt: off
COMMON_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "but", "by", "can", "did", "do", "does",
    "for", "from", "had", "has", "have", "how", "i", "in", "is", "it", "its", "me", "my", "of",
    "on", "or", "our", "so", "that", "the", "their", "then", "they", "this", "to", "us", "was",
    "we", "were", "what", "when", "which", "who", "why", "will", "with", "would", "you", "your",
}
# fmt: on


class Embedder(Protocol):
    """Turns text into vectors, so that texts about the same thing are close together."""

    # Saved next to each vector, because vectors from different models cannot be compared.
    model: str

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector of EMBEDDING_DIMENSIONS numbers per text, in the same order."""
        ...


class FakeEmbedder:
    """Works offline and for free, and always gives the same vector for the same text.

    It counts words, so texts are close only if they share words. It does not know that "Postgres"
    and "database" are related. Good enough for local work and tests, not for judging quality.
    """

    model = "fake-word-hash-v1"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [embed_words(text) for text in texts]


def content_words(text: str) -> list[str]:
    """The words that say what a text is about, in lower case."""
    return [word for word in WORD.findall(text.lower()) if word not in COMMON_WORDS]


def embed_words(text: str) -> list[float]:
    # Fall back to something, because the distance to an all-zero vector is undefined.
    words = content_words(text) or WORD.findall(text.lower()) or [text]

    vector = [0.0] * EMBEDDING_DIMENSIONS
    for word, count in Counter(words).items():
        # Python's own hash() changes between processes, which would break stored vectors.
        digest = hashlib.blake2b(word.encode(), digest_size=8).digest()
        vector[int.from_bytes(digest) % EMBEDDING_DIMENSIONS] += 1 + math.log(count)
    length = math.hypot(*vector)
    return [value / length for value in vector]
