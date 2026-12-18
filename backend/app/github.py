"""Reading a public GitHub repository, in memory only.

Nothing here writes repository files to disk, and nothing here imports or runs
them. Repository contents are treated purely as bytes and then as text.
"""

from __future__ import annotations

import io
import re
import tarfile
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from .config import Settings
from .languages import is_supported_source
from .errors import (
    BadRepoUrl,
    GitHubRateLimited,
    GitHubUnavailable,
    RepoEmpty,
    RepoNotFound,
    RepoPrivate,
    RepoTooBig,
)

GITHUB_API = "https://api.github.com"

_NAME = r"[A-Za-z0-9._-]+"
_SHORT_RE = re.compile(rf"^({_NAME})/({_NAME})$")


@dataclass(frozen=True)
class RepoRef:
    owner: str
    repo: str

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.repo}"


@dataclass
class RepoFile:
    path: str          # path inside the repo, without the tarball's top folder
    text: str


@dataclass
class RepoSnapshot:
    owner: str
    repo: str
    sha: str
    default_branch: str
    files: list[RepoFile]

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.repo}"


def _clean_name(repo: str) -> str:
    if repo.endswith(".git"):
        repo = repo[: -len(".git")]
    return repo


def _valid(owner: str, repo: str) -> bool:
    return bool(
        owner
        and repo
        and re.fullmatch(_NAME, owner)
        and re.fullmatch(_NAME, repo)
        and repo not in {".", ".."}
        and owner not in {".", ".."}
    )


def parse_repo_url(raw: str) -> RepoRef:
    """Accept the shapes a student is likely to paste. Reject every other host."""
    if not raw or not raw.strip():
        raise BadRepoUrl()
    text = raw.strip()

    # git@github.com:owner/repo.git
    if text.startswith("git@"):
        m = re.fullmatch(rf"git@github\.com:({_NAME})/({_NAME})", text)
        if not m:
            raise BadRepoUrl()
        owner, repo = m.group(1), _clean_name(m.group(2))
        if not _valid(owner, repo):
            raise BadRepoUrl()
        return RepoRef(owner, repo)

    # ssh://git@github.com/owner/repo.git
    if text.startswith("ssh://"):
        parsed = urlparse(text)
        if (parsed.hostname or "").lower() != "github.com":
            raise BadRepoUrl()
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) < 2:
            raise BadRepoUrl()
        owner, repo = parts[0], _clean_name(parts[1])
        if not _valid(owner, repo):
            raise BadRepoUrl()
        return RepoRef(owner, repo)

    # owner/repo
    m = _SHORT_RE.fullmatch(text)
    if m:
        owner, repo = m.group(1), _clean_name(m.group(2))
        if not _valid(owner, repo):
            raise BadRepoUrl()
        return RepoRef(owner, repo)

    candidate = text if "://" in text else "https://" + text
    parsed = urlparse(candidate)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise BadRepoUrl()
    host = (parsed.hostname or "").lower()
    if host not in {"github.com", "www.github.com"}:
        raise BadRepoUrl()
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        raise BadRepoUrl()
    owner, repo = parts[0], _clean_name(parts[1])
    if not _valid(owner, repo):
        raise BadRepoUrl()
    return RepoRef(owner, repo)


def _headers(settings: Settings) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "DefendMyRepo",
    }
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    return headers


def _raise_for_github(response: httpx.Response, ref: RepoRef) -> None:
    if response.status_code == 404:
        raise RepoNotFound()
    if response.status_code in (403, 429):
        remaining = response.headers.get("x-ratelimit-remaining")
        if remaining == "0" or "rate limit" in response.text.lower():
            raise GitHubRateLimited()
        raise RepoNotFound()
    if response.status_code >= 400:
        raise GitHubUnavailable()


def _is_source(path: str) -> bool:
    return is_supported_source(path)


def _read_tarball(blob: bytes, settings: Settings) -> list[RepoFile]:
    """Walk the tar stream, enforcing limits as each member is read."""
    files: list[RepoFile] = []
    unpacked = 0
    try:
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r|gz") as tar:
            for member in tar:
                if not member.isfile():
                    continue
                unpacked += max(member.size, 0)
                if unpacked > settings.max_unpacked_bytes:
                    raise RepoTooBig(
                        "That repository unpacks to more than 250 MB, which is too "
                        "large for us to read. Try a smaller project."
                    )
                path = member.name.split("/", 1)[1] if "/" in member.name else member.name
                if not _is_source(path):
                    continue
                if member.size > settings.max_file_bytes:
                    # A single enormous Python file is skipped, not fatal.
                    continue
                if len(files) >= settings.max_source_files:
                    break
                handle = tar.extractfile(member)
                if handle is None:
                    continue
                raw = handle.read(settings.max_file_bytes + 1)
                if len(raw) > settings.max_file_bytes:
                    continue
                try:
                    text = raw.decode("utf-8")
                except UnicodeDecodeError:
                    continue
                files.append(RepoFile(path=path, text=text))
    except tarfile.TarError as exc:  # pragma: no cover - malformed archive
        raise GitHubUnavailable(
            "GitHub sent us an archive we couldn't read. Please try again."
        ) from exc
    return files


async def fetch_repo(raw_url: str, settings: Settings) -> RepoSnapshot:
    """Resolve the link, check it is public, and read its Python files in memory."""
    ref = parse_repo_url(raw_url)
    headers = _headers(settings)

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(30.0), follow_redirects=True, headers=headers
    ) as client:
        try:
            meta_response = await client.get(f"{GITHUB_API}/repos/{ref.owner}/{ref.repo}")
        except httpx.HTTPError as exc:
            raise GitHubUnavailable() from exc
        _raise_for_github(meta_response, ref)
        meta = meta_response.json()

        # Refuse private repositories even when our own token can see them.
        if meta.get("private"):
            raise RepoPrivate()
        if meta.get("size") == 0 and not meta.get("default_branch"):
            raise RepoEmpty()

        default_branch = meta.get("default_branch") or "main"

        try:
            commit_response = await client.get(
                f"{GITHUB_API}/repos/{ref.owner}/{ref.repo}/commits/{default_branch}"
            )
        except httpx.HTTPError as exc:
            raise GitHubUnavailable() from exc
        if commit_response.status_code == 409:
            raise RepoEmpty()
        _raise_for_github(commit_response, ref)
        sha = commit_response.json().get("sha")
        if not sha:
            raise RepoEmpty()

        url = f"{GITHUB_API}/repos/{ref.owner}/{ref.repo}/tarball/{sha}"
        buffer = bytearray()
        try:
            async with client.stream("GET", url) as response:
                if response.status_code >= 400:
                    await response.aread()
                    _raise_for_github(response, ref)
                async for chunk in response.aiter_bytes():
                    buffer.extend(chunk)
                    if len(buffer) > settings.max_download_bytes:
                        raise RepoTooBig()
        except httpx.HTTPError as exc:
            raise GitHubUnavailable() from exc

    files = _read_tarball(bytes(buffer), settings)
    return RepoSnapshot(
        owner=ref.owner,
        repo=ref.repo,
        sha=sha,
        default_branch=default_branch,
        files=files,
    )
