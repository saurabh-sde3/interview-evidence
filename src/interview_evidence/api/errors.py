import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from interview_evidence.parsing import TranscriptError
from interview_evidence.rating import InvalidRatingError
from interview_evidence.reviews import ReviewError
from interview_evidence.transcripts import CandidateError

logger = logging.getLogger(__name__)


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, invalid_request)
    app.add_exception_handler(TranscriptError, unreadable)
    app.add_exception_handler(CandidateError, conflict)
    app.add_exception_handler(ReviewError, conflict)
    app.add_exception_handler(InvalidRatingError, unusable_answer)


def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
    """Say what is wrong, without FastAPI's copy of the input.

    The input can be a whole interview, and error responses often end up in logs.
    """
    detail = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


def unreadable(_: Request, error: TranscriptError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=422)


def conflict(_: Request, error: ValueError) -> JSONResponse:
    """The request is fine by itself, but does not fit what is saved."""
    return JSONResponse({"detail": str(error)}, status_code=409)


def unusable_answer(_: Request, error: InvalidRatingError) -> JSONResponse:
    """The model is at fault, not the request, so trying again can help."""
    logger.warning("Unusable model answer: %s", error)
    return JSONResponse(
        {"detail": "The model gave an unusable answer. Try again."}, status_code=502
    )
