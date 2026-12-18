"""The HTTP API.

Two rules shape this file:
  * `expected` never reaches the browser before the answers are handed in.
  * No database connection is held open across a GitHub or Gemini call.
"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .ai import mark_answers, write_questions
from .analyzer import (
    MIN_FUNCTIONS_FOR_INTERVIEW, FunctionInfo, analyze_files, pick_functions, repo_stats,
)
from sqlalchemy import select

from .config import get_settings
from .db import (
    Interview, QuestionSet, count_ai_interviews_today, find_question_set,
    get_engine, hash_visitor, init_db, new_interview_id, session_scope,
)
from .errors import (
    AiNotConfigured, AppError, DailyLimitReached, InterviewNotFound,
    NoSourceFound, NotEnoughCode,
)
from .github import fetch_repo
from .practice import build_practice_questions, practice_result
from .topics import suggest_topics

logger = logging.getLogger("defendmyrepo")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="DefendMyRepo", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Gemini-Key"],
)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content=exc.to_dict())


def _cors_headers(request: Request) -> dict[str, str]:
    """The CORS headers Starlette would have added, for a response it cannot.

    An unhandled exception is turned into a response by Starlette's server
    error layer, which sits *outside* CORSMiddleware, so that one response
    goes out with no Access-Control-Allow-Origin. The browser then reports a
    CORS failure and throws the body away, hiding the real error from the
    very person trying to debug it. Every other response is unaffected.
    """
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") in get_settings().allowed_origins:
        return {
            "Access-Control-Allow-Origin": origin,
            "Vary": "Origin",
        }
    return {}


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "code": "internal_error",
            "message": "Something went wrong on our side. Please try again in a moment.",
            # The exception's class name, and nothing else: no message, no
            # stack, no file paths. Enough to tell a database problem from a
            # network one without publishing anything about the server.
            "detail": type(exc).__name__,
        },
        headers=_cors_headers(request),
    )


# --------------------------------------------------------------------------
# Request and response shapes
# --------------------------------------------------------------------------

class StartInterview(BaseModel):
    repo_url: str = Field(min_length=1, max_length=500)
    practice: bool = False


class SubmitAnswers(BaseModel):
    answers: list[str] = Field(default_factory=list)


def _visitor_hash(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        ip = forwarded.split(",")[0].strip()
    else:
        ip = request.client.host if request.client else "unknown"
    return hash_visitor(ip)


def _public_question(question: dict[str, Any], function: dict[str, Any] | None) -> dict:
    """Everything the browser may see before submission. `expected` is dropped
    here, which is the only place questions are turned into a response."""
    return {
        "kind": question.get("kind", "design"),
        "question": question["question"],
        "line_start": question["line_start"],
        "line_end": question["line_end"],
        "function": function,
    }


def _public_function(info: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": info["id"],
        "path": info["path"],
        "name": info["name"],
        "line_start": info["line_start"],
        "line_end": info["line_end"],
        "source": info["source"],
        "shortened": info.get("shortened", False),
        "traits": info.get("traits", []),
    }


def _interview_payload(interview: Interview) -> dict[str, Any]:
    stored = interview.questions_data
    functions = {f["id"]: _public_function(f) for f in stored["functions"]}
    payload: dict[str, Any] = {
        "id": interview.id,
        "repo": interview.repo,
        "sha": interview.sha,
        "mode": interview.mode,
        "submitted": interview.submitted,
        "created_at": interview.created_at.isoformat(),
        "questions": [
            _public_question(q, functions.get(q["function_id"]))
            for q in stored["questions"]
        ],
        "topics": stored.get("topics", []),
    }
    if interview.submitted:
        payload["result"] = interview.result_data
        payload["answers"] = interview.answers_data
    return payload


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------

@app.get("/api/health")
async def health() -> dict[str, Any]:
    settings = get_settings()

    # Whether the database answers at all. Without this a misconfigured
    # DATABASE_URL shows up only as a 500 on the first real interview, with
    # nothing to say which of the moving parts is wrong. The reason is the
    # exception's class name only: a connection string holds a password, and
    # the message quoting it would put it in a public response.
    # Query a real table, not SELECT 1. Connecting and having the schema in
    # place are different failures: a missing table still answers SELECT 1
    # happily and then breaks the first interview instead.
    database = "ok"
    engine_name = "unknown"
    try:
        engine_name = get_engine().dialect.name
        with session_scope() as session:
            session.execute(select(QuestionSet.id).limit(1)).first()
    except Exception as exc:  # noqa: BLE001 - reporting, not handling
        database = f"unavailable ({type(exc).__name__})"
        logger.exception("health check could not read the question_sets table")

    # Which engine, by name only — never the URL, which holds a password.
    # Without DATABASE_URL the app quietly falls back to SQLite, which reads
    # happily from a read-only filesystem and only fails on the first write,
    # a long way from the cause. Saying so here makes that obvious at a glance.
    return {
        "status": "ok" if database == "ok" else "degraded",
        "database": database,
        "database_engine": engine_name,
        "ai_available": settings.ai_available,
        "model": settings.gemini_model if settings.ai_available else None,
    }


@app.post("/api/interviews")
async def start_interview(
    body: StartInterview,
    request: Request,
    x_gemini_key: str | None = Header(default=None, alias="X-Gemini-Key"),
) -> dict[str, Any]:
    settings = get_settings()
    visitor = _visitor_hash(request)

    own_key = (x_gemini_key or "").strip() or None
    use_ai = not body.practice
    uses_server_key = use_ai and own_key is None

    if use_ai and own_key is None and not settings.ai_available:
        raise AiNotConfigured()

    # Check the daily allowance before doing any slow work, and close the
    # connection again before touching the network.
    if uses_server_key:
        session = session_scope()
        try:
            used = count_ai_interviews_today(session, visitor)
        finally:
            session.close()
        if used >= settings.daily_ai_interviews:
            allowance = settings.daily_ai_interviews
            raise DailyLimitReached(
                f"You've used your {allowance} AI "
                f"{'interview' if allowance == 1 else 'interviews'} for today. "
                "Come back tomorrow, use your own Gemini key, or practise without AI."
            )

    # --- network work, with no database connection held -------------------
    snapshot = await fetch_repo(body.repo_url, settings)
    if not snapshot.files:
        logger.warning("no readable source in %s at %s",
                       snapshot.full_name, snapshot.sha[:8])
        raise NoSourceFound()

    all_functions = analyze_files(snapshot.files)
    if len(all_functions) < MIN_FUNCTIONS_FOR_INTERVIEW:
        logger.warning("only %d usable functions in %s across %d source files",
                    len(all_functions), snapshot.full_name, len(snapshot.files))
        raise NotEnoughCode()

    chosen = pick_functions(all_functions)
    stats = repo_stats(all_functions, len(snapshot.files))
    repo_name = snapshot.full_name

    questions: list[dict[str, Any]] | None = None
    reused = False

    if use_ai:
        # Questions already written for this exact commit are reused, so the AI
        # is never asked to write questions for the same commit twice.
        session = session_scope()
        try:
            existing = find_question_set(session, repo_name, snapshot.sha)
            if existing is not None:
                stored = existing.questions_data
                questions = stored["questions"]
                chosen = [FunctionInfo(**f) for f in stored["functions"]]
                reused = True
        finally:
            session.close()

        if questions is None:
            api_key = own_key or settings.gemini_api_key
            assert api_key is not None
            questions = await write_questions(
                chosen, api_key=api_key, model=settings.gemini_model
            )
            # Keep only the functions the questions actually landed on.
            asked_ids = {q["function_id"] for q in questions}
            chosen = [f for f in chosen if f.id in asked_ids]
    else:
        questions = build_practice_questions(chosen)
        chosen = [f for f in chosen if f.id in {q["function_id"] for q in questions}]

    # What to revise, chosen from what this repository actually imports and
    # what the analyzer found in it. Stored with the interview so the report
    # still shows them later.
    topics = suggest_topics(snapshot.files, chosen)

    stored_blob = {
        "questions": questions,
        "functions": [f.to_dict() for f in chosen],
        "topics": topics,
    }

    interview_id = new_interview_id()
    session = session_scope()
    try:
        if use_ai and not reused:
            # Cached against repo + sha, so this commit never costs a second
            # question-writing call, whoever's key paid for the first one.
            session.add(QuestionSet(
                repo=repo_name, sha=snapshot.sha,
                questions=json.dumps(stored_blob), stats=json.dumps(stats),
            ))
        interview = Interview(
            id=interview_id,
            repo=repo_name,
            sha=snapshot.sha,
            mode="ai" if use_ai else "practice",
            uses_server_key=1 if uses_server_key else 0,
            visitor_hash=visitor,
            questions=json.dumps(stored_blob),
        )
        session.add(interview)
        try:
            session.commit()
        except Exception:
            # A racing request may have cached the same commit first; the
            # interview itself still matters more than the cache row.
            session.rollback()
            interview = Interview(
                id=interview_id,
                repo=repo_name,
                sha=snapshot.sha,
                mode="ai" if use_ai else "practice",
                uses_server_key=1 if uses_server_key else 0,
                visitor_hash=visitor,
                questions=json.dumps(stored_blob),
            )
            session.add(interview)
            session.commit()
        payload = _interview_payload(interview)
    finally:
        session.close()

    payload["stats"] = stats
    payload["default_branch"] = snapshot.default_branch
    return payload


@app.get("/api/interviews/{interview_id}")
async def read_interview(interview_id: str) -> dict[str, Any]:
    session = session_scope()
    try:
        interview = session.get(Interview, interview_id)
        if interview is None:
            raise InterviewNotFound()
        return _interview_payload(interview)
    finally:
        session.close()


@app.post("/api/interviews/{interview_id}/submit")
async def submit_answers(
    interview_id: str,
    body: SubmitAnswers,
    x_gemini_key: str | None = Header(default=None, alias="X-Gemini-Key"),
) -> dict[str, Any]:
    settings = get_settings()

    session = session_scope()
    try:
        interview = session.get(Interview, interview_id)
        if interview is None:
            raise InterviewNotFound()
        # Handing in twice returns the first result and never calls the AI again.
        if interview.submitted:
            return _interview_payload(interview)
        stored = interview.questions_data
        mode = interview.mode
    finally:
        session.close()

    questions = stored["questions"]
    functions = {f["id"]: FunctionInfo(**f) for f in stored["functions"]}
    answers = [
        (body.answers[i] if i < len(body.answers) and isinstance(body.answers[i], str)
         else "")
        for i in range(len(questions))
    ]

    if mode == "practice":
        result = practice_result(questions, answers)
    else:
        own_key = (x_gemini_key or "").strip() or None
        api_key = own_key or settings.gemini_api_key
        if not api_key:
            raise AiNotConfigured()
        # If this raises, nothing below runs, so nothing is saved and the
        # student can hand in again.
        result = await mark_answers(
            questions, answers, functions,
            api_key=api_key, model=settings.gemini_model,
        )

    session = session_scope()
    try:
        interview = session.get(Interview, interview_id)
        if interview is None:
            raise InterviewNotFound()
        if interview.submitted:
            return _interview_payload(interview)
        interview.answers = json.dumps(answers)
        interview.result = json.dumps(result)
        session.add(interview)
        session.commit()
        return _interview_payload(interview)
    finally:
        session.close()
