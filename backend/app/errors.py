"""Typed application errors. Every error carries a machine code and a message
that says what went wrong and what the student should do next."""

from __future__ import annotations


class AppError(Exception):
    """Base error. `code` is stable and machine readable, `message` is for humans."""

    code = "internal_error"
    status = 500
    message = "Something went wrong on our side. Please try again in a moment."

    def __init__(self, message: str | None = None, *, code: str | None = None,
                 status: int | None = None) -> None:
        if message is not None:
            self.message = message
        if code is not None:
            self.code = code
        if status is not None:
            self.status = status
        super().__init__(self.message)

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


class BadRepoUrl(AppError):
    code = "bad_link"
    status = 400
    message = (
        "That doesn't look like a public GitHub repository link. "
        "Paste something like https://github.com/owner/repo and try again."
    )


class RepoNotFound(AppError):
    code = "repo_not_found"
    status = 404
    message = (
        "We couldn't find that repository on GitHub. "
        "Check the spelling of the owner and repository name, and that it still exists."
    )


class RepoPrivate(AppError):
    code = "repo_private"
    status = 403
    message = (
        "That repository is private. DefendMyRepo only reads public repositories. "
        "Make it public, or paste a different link."
    )


class RepoEmpty(AppError):
    code = "repo_empty"
    status = 422
    message = (
        "That repository has no commits yet. Push some code to it first, "
        "then paste the link again."
    )


class NoSourceFound(AppError):
    code = "no_source"
    status = 422
    message = (
        "We couldn't find any source files we can read in that repository. "
        "We read Python, JavaScript, TypeScript, Java, Go, Rust, C, C++, C#, "
        "Ruby, PHP, Kotlin, Swift and Scala. Notebooks and config-only "
        "repositories won't work."
    )


# Kept so older callers and stored errors still resolve.
NoPythonFound = NoSourceFound


class NotEnoughCode(AppError):
    code = "too_small"
    status = 422
    message = (
        "There isn't enough code here for an interview. "
        "Paste a repository with a few more functions in it."
    )


class RepoTooBig(AppError):
    code = "too_big"
    status = 422
    message = (
        "That repository is too large for us to read on a free plan. "
        "Try a smaller project, or a repository under 30 MB."
    )


class GitHubRateLimited(AppError):
    code = "github_limit"
    status = 429
    message = (
        "GitHub is rate limiting us right now. "
        "Please wait a few minutes and start the interview again."
    )


class GitHubUnavailable(AppError):
    code = "github_unavailable"
    status = 502
    message = (
        "We couldn't reach GitHub just now. "
        "Please try again in a moment."
    )


class AiUnavailable(AppError):
    code = "ai_unavailable"
    status = 502
    message = (
        "The AI examiner didn't answer. Your interview is still saved, "
        "so you can hand your answers in again."
    )


class AiRateLimited(AppError):
    code = "ai_limit"
    status = 429
    message = (
        "The AI examiner has hit its free-tier limit. Wait a minute and try again, "
        "or use your own Gemini key, or practise without AI."
    )


class AiKeyRejected(AppError):
    code = "key_rejected"
    status = 401
    message = (
        "Gemini rejected that API key. Check you copied the whole key from "
        "Google AI Studio, or practise without AI."
    )


class DailyLimitReached(AppError):
    code = "daily_limit"
    status = 429
    message = (
        "You've used your 2 AI interviews for today. "
        "Come back tomorrow, use your own Gemini key, or practise without AI."
    )


class InterviewNotFound(AppError):
    code = "interview_not_found"
    status = 404
    message = (
        "We couldn't find that interview. The link may be wrong, or it may have "
        "been started on another server. Start a new interview."
    )


class AiNotConfigured(AppError):
    code = "ai_unavailable"
    status = 503
    message = (
        "No AI key is set up on this server. Paste your own Gemini key, "
        "or practise without AI."
    )
