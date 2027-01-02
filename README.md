# Interview Evidence

Interview Evidence helps technical recruiters and hiring teams turn an interview transcript and a
scoring rubric into a draft scorecard. Every rating points to the exact quote that supports it. If
the transcript has no evidence for a skill, the scorecard says "not covered" instead of guessing.
A human always makes the final decision.

**Status:** early development. The code can parse and store a transcript, find the answers closest to
each rubric skill, collect checked quotes from them and save a draft scorecard with a result for every
skill in a rubric. A person can then review and finalize it. All of this works over
the API. There is no web page or authentication yet, so run it only on your own machine.
[docs/roadmap.md](docs/roadmap.md) shows what is done and what comes next.

## Transcript formats

| Format | What it accepts |
| --- | --- |
| `text` | Turns that start with a name, a timestamp or both, like `[00:01:05] Candidate: ...` |
| `vtt` | WebVTT, with speakers in `<v Name>` tags or as `Name: ...` |
| `srt` | SubRip, with speakers as `Name: ...` |
| `notes` | Free-form notes. Each paragraph or list item is kept as its own entry, without a speaker |

A transcript can be pasted as text or uploaded as a UTF-8 file of up to 2 MB.

The person uploading chooses the format, because `SQL: strong` in notes looks just like a speaker
name. When the source doesn't say who spoke, the speaker stays empty instead of being guessed.

Before a transcript can be used, a person marks which speaker is the candidate. Only that speaker's
words count as evidence, so a question like "Have you used Kafka?" can never support a rating. Notes
have no speakers, so every note can be used.

## Checking quotes

A model only proposes quotes. Each one is looked up in the passage it was taken from, and dropped if
the words are not there. Differences in spacing, letter case and quote marks are allowed. A quote
that is found is widened to whole sentences, so "used Kafka" can't be cut out of "I have never used
Kafka". What people see is always the transcript's own text, not the model's copy.

## Rating a skill

The model that suggests a score sees only the checked quotes and the rubric levels, not the rest of
the transcript. It has to say which quotes support the score. A score that is not in the rubric, or
that points to no quote, is an error and never reaches a scorecard.

Each skill ends up as one of these:

| Status | Meaning |
| --- | --- |
| `rated` | There is a suggested score and at least one quote that supports it |
| `unclear` | The skill came up, but the quotes do not say enough to choose a level |
| `not_covered` | No checked quote was found. The model is not asked for a score |

Quotes that the score is not based on are kept as well, so a person can see what was left out. The
number of rejected quotes is kept too. If a skill is "not covered" but quotes were rejected, it is
worth reading the transcript.

A saved scorecard stores where each quote is in the transcript, not a copy of it. Deleting a
transcript also deletes its scorecards. A rubric that a scorecard uses cannot be deleted, and the
candidate of a transcript cannot be changed once it has a scorecard.

## Human review

A draft is only a suggestion. A person goes through every skill and keeps the score, changes it or
leaves it empty. A change needs a note that says why. The draft score is never overwritten, so it
stays visible where the person and the model disagreed.

A scorecard can be finalized only when every skill has been reviewed. After that it cannot be changed.

## Models

The embedding model and the language model are both offline fakes for now. They compare shared
words, so they are free and repeatable, which suits local work and tests, but they do not understand
meaning. Real models will plug into the same interfaces.

## Using the API

| Step | Request |
| --- | --- |
| 1. Add a rubric | `POST /rubrics` |
| 2. Add a transcript | `POST /transcripts` with pasted text, or `POST /transcripts/upload` with a file |
| 3. Mark the candidate | `PUT /transcripts/{id}/candidate` (not needed for notes) |
| 4. Draft a scorecard | `POST /scorecards` with the transcript and rubric ids |
| 5. Review each skill | `PUT /scorecards/{id}/skills/{skill_id}/review` |
| 6. Approve it | `POST /scorecards/{id}/finalize` |

A request that is not valid gets a 422. A request that does not fit what is saved, like changing a
final scorecard, gets a 409. Both say why, and neither repeats the interview text. Drafting happens
within the request for now.

## Run it locally

You need Docker and [uv](https://docs.astral.sh/uv/), which also installs Python 3.12 if it is missing.

```bash
docker compose up -d --wait
uv sync
uv run alembic upgrade head
uv run uvicorn --factory interview_evidence.main:create_app --reload
```

Then open <http://localhost:8000/docs> or check
<http://localhost:8000/health/ready>, which also confirms that the database is reachable.

Settings come from `IE_*` environment variables or a `.env` file. See `.env.example`.

## Checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

The tests need the database from Docker Compose to be running. They create their own
`interview_evidence_test` database and never touch your local data.

After changing a model, create a migration with
`uv run alembic revision --autogenerate -m "what changed"` and review it.

## License

MIT
