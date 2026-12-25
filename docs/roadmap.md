# Roadmap

Each item is meant to be one small, tested change. Items are done roughly in order.

## 1. Foundation
- [x] Project skeleton, settings, liveness check, CI
- [x] PostgreSQL in Docker Compose, readiness check
- [ ] Dockerfile for the API, added to Docker Compose

## 2. Rubrics and transcripts
- [x] Alembic, rubric schemas and tables, first migration
- [x] Transcript and transcript turn tables and migration
- [x] Parse speakers and timestamps from plain text transcripts
- [x] Parse WebVTT and SRT files
- [x] Handle free-form notes that have no speakers
- [ ] Let a person mark which speaker is the candidate, so questions are never used as evidence

## 3. Evidence retrieval
- [ ] Split transcripts into chunks that keep turn and character positions
- [ ] Embedding interface with an offline fake implementation
- [ ] Store embeddings with pgvector
- [ ] Find candidate chunks for each rubric skill

## 4. Evidence extraction
- [ ] LLM provider interface and offline fake provider (the default)
- [ ] Structured output schema for extracted evidence
- [ ] Evidence extraction service
- [ ] Reject quotes that are not in the transcript

## 5. Scorecards
- [ ] Rate each skill from verified evidence only
- [ ] Mark skills without evidence as "not covered"
- [ ] Scorecard tables and migration
- [ ] Human review: change a rating, add a note, finalize

## 6. API
- [ ] Rubric endpoints
- [ ] Transcript upload endpoints
- [ ] Scorecard endpoints

## 7. Background processing
- [ ] LocalStack in Docker Compose, transcript files in S3
- [ ] SQS queue and worker
- [ ] Safe retries, idempotent jobs and a dead-letter queue

## 8. Amazon Bedrock
- [ ] Bedrock provider, tested with stubbed responses
- [ ] Timeouts, retries and handling of invalid model output

## 9. Quality and safety
- [ ] Evaluation set made of invented transcripts
- [ ] Accuracy measures: quote validity, skill coverage, rating agreement
- [ ] PII redaction before text reaches a model
- [ ] Authentication, and access limited to the owner's data

## 10. Using and running it
- [ ] Simple web page to upload and review
- [ ] Structured logs, request ids and metrics
- [ ] Token and cost tracking per scorecard
- [ ] AWS CDK stack in Python (synthesized only)
- [ ] Architecture notes and decision records
