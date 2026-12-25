# Interview Evidence

Interview Evidence helps technical recruiters and hiring teams turn an interview transcript and a
scoring rubric into a draft scorecard. Every rating points to the exact quote that supports it. If
the transcript has no evidence for a skill, the scorecard says "not covered" instead of guessing.
A human always makes the final decision.

**Status:** early development. The service skeleton and the rubric and transcript data models are
in place; the scorecard features are not built yet. [docs/roadmap.md](docs/roadmap.md) shows what is done and what comes next.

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
