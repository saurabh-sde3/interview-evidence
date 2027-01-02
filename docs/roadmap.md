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
- [x] Let a person mark which speaker is the candidate, so questions are never used as evidence

## 3. Evidence retrieval
- [x] Split transcripts into chunks that keep turn and character positions
- [x] Embedding interface with an offline fake implementation
- [x] Store embeddings with pgvector
- [x] Find candidate chunks for each rubric skill

## 4. Evidence extraction
- [x] LLM provider interface and offline fake provider (the default)
- [x] Structured output schema for extracted evidence
- [x] Evidence extraction service
- [x] Reject quotes that are not in the transcript

## 5. Scorecards
- [x] Rate each skill from verified evidence only
- [x] Mark skills without evidence as "not covered"
- [x] Scorecard tables and migration
- [x] Human review: change a rating, add a note, finalize

## 6. API
- [x] Rubric endpoints
- [x] Transcript upload endpoints
- [x] Draft and read scorecards
- [ ] Review and finalize scorecards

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
