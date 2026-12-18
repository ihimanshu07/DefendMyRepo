from __future__ import annotations

import httpx
import pytest
import respx

from app.config import Settings
from app.errors import (
    BadRepoUrl, GitHubRateLimited, RepoEmpty, RepoNotFound, RepoPrivate, RepoTooBig,
)
from app.github import fetch_repo, parse_repo_url
from tests.conftest import SAMPLE_APP, make_tarball

API = "https://api.github.com"


@pytest.fixture
def settings():
    return Settings()


# -- link parsing -----------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("github.com/octo/demo", "octo/demo"),
    ("https://github.com/octo/demo", "octo/demo"),
    ("http://github.com/octo/demo", "octo/demo"),
    ("https://www.github.com/octo/demo/", "octo/demo"),
    ("https://github.com/octo/demo.git", "octo/demo"),
    ("https://github.com/octo/demo/blob/main/app/main.py", "octo/demo"),
    ("https://github.com/octo/demo/tree/main/app?tab=readme", "octo/demo"),
    ("git@github.com:octo/demo.git", "octo/demo"),
    ("ssh://git@github.com/octo/demo.git", "octo/demo"),
    ("octo/demo", "octo/demo"),
    ("  https://github.com/octo/demo  ", "octo/demo"),
    ("https://github.com/octo/my.demo-2_x", "octo/my.demo-2_x"),
])
def test_valid_links(raw, expected):
    assert parse_repo_url(raw).full_name == expected


@pytest.mark.parametrize("raw", [
    "", "   ", "https://gitlab.com/octo/demo", "https://bitbucket.org/octo/demo",
    "git@gitlab.com:octo/demo.git", "https://github.com/octo", "https://github.com/",
    "not a url at all", "https://githubbcom/octo/demo", "ftp://github.com/octo/demo",
    "https://github.com.evil.com/octo/demo", "javascript:alert(1)",
    "https://evil.com/github.com/octo/demo", "octo", "/octo/demo/x/y/z",
])
def test_invalid_links(raw):
    with pytest.raises(BadRepoUrl):
        parse_repo_url(raw)


# -- fetching ---------------------------------------------------------------

def mock_repo(mock, *, files=None, private=False, sha="abc123def456",
              branch="main", tar=None):
    mock.get(f"{API}/repos/octo/demo").mock(
        return_value=httpx.Response(200, json={
            "private": private, "default_branch": branch, "size": 40,
            "full_name": "octo/demo",
        })
    )
    mock.get(f"{API}/repos/octo/demo/commits/{branch}").mock(
        return_value=httpx.Response(200, json={"sha": sha})
    )
    body = tar if tar is not None else make_tarball(files or {"app/main.py": SAMPLE_APP})
    mock.get(f"{API}/repos/octo/demo/tarball/{sha}").mock(
        return_value=httpx.Response(200, content=body)
    )


@respx.mock
async def test_reads_source_files_in_memory(settings):
    mock_repo(respx.mock, files={
        "app/main.py": SAMPLE_APP,
        "README.md": "# hello",
        "app/logo.png": "binaryish",
    })
    snapshot = await fetch_repo("https://github.com/octo/demo", settings)
    assert snapshot.sha == "abc123def456"
    assert snapshot.full_name == "octo/demo"
    assert [f.path for f in snapshot.files] == ["app/main.py"]
    assert snapshot.files[0].text == SAMPLE_APP


@respx.mock
async def test_private_repo_is_refused(settings):
    respx.get(f"{API}/repos/octo/demo").mock(
        return_value=httpx.Response(200, json={"private": True, "default_branch": "main"})
    )
    with pytest.raises(RepoPrivate):
        await fetch_repo("https://github.com/octo/demo", settings)


@respx.mock
async def test_private_repo_refused_even_with_server_token():
    settings = Settings()
    settings.github_token = "ghp_pretend"
    respx.get(f"{API}/repos/octo/demo").mock(
        return_value=httpx.Response(200, json={"private": True, "default_branch": "main"})
    )
    with pytest.raises(RepoPrivate):
        await fetch_repo("https://github.com/octo/demo", settings)
    # The token was offered to GitHub, but privacy still wins.
    sent = respx.calls[0].request
    assert sent.headers["authorization"] == "Bearer ghp_pretend"


@respx.mock
async def test_missing_repo(settings):
    respx.get(f"{API}/repos/octo/demo").mock(return_value=httpx.Response(404, json={}))
    with pytest.raises(RepoNotFound):
        await fetch_repo("https://github.com/octo/demo", settings)


@respx.mock
async def test_rate_limit(settings):
    respx.get(f"{API}/repos/octo/demo").mock(
        return_value=httpx.Response(
            403, json={"message": "API rate limit exceeded"},
            headers={"x-ratelimit-remaining": "0"},
        )
    )
    with pytest.raises(GitHubRateLimited):
        await fetch_repo("https://github.com/octo/demo", settings)


@respx.mock
async def test_empty_repo(settings):
    respx.get(f"{API}/repos/octo/demo").mock(
        return_value=httpx.Response(200, json={"private": False, "default_branch": "main", "size": 0})
    )
    respx.get(f"{API}/repos/octo/demo/commits/main").mock(
        return_value=httpx.Response(409, json={"message": "Git Repository is empty."})
    )
    with pytest.raises(RepoEmpty):
        await fetch_repo("https://github.com/octo/demo", settings)


@respx.mock
async def test_download_limit_enforced_while_streaming(settings):
    settings.max_download_bytes = 1024
    mock_repo(respx.mock, tar=b"x" * 5000)
    with pytest.raises(RepoTooBig):
        await fetch_repo("https://github.com/octo/demo", settings)


@respx.mock
async def test_unpacked_limit_enforced(settings):
    settings.max_unpacked_bytes = 500
    mock_repo(respx.mock, files={
        "app/a.py": "x = 1\n" * 200,
        "app/b.py": "y = 2\n" * 200,
    })
    with pytest.raises(RepoTooBig):
        await fetch_repo("https://github.com/octo/demo", settings)


@respx.mock
async def test_oversized_single_file_is_skipped(settings):
    settings.max_file_bytes = 100
    mock_repo(respx.mock, files={
        "app/big.py": "# pad\n" * 500,
        "app/small.py": "x = 1\n",
    })
    snapshot = await fetch_repo("https://github.com/octo/demo", settings)
    assert [f.path for f in snapshot.files] == ["app/small.py"]


@respx.mock
async def test_source_file_count_limit(settings):
    settings.max_source_files = 3
    mock_repo(respx.mock, files={f"app/m{i}.py": "x = 1\n" for i in range(10)})
    snapshot = await fetch_repo("https://github.com/octo/demo", settings)
    assert len(snapshot.files) == 3


@respx.mock
async def test_non_default_branch_is_used(settings):
    mock_repo(respx.mock, branch="develop")
    snapshot = await fetch_repo("octo/demo", settings)
    assert snapshot.default_branch == "develop"
    assert any("commits/develop" in str(call.request.url) for call in respx.calls)


@respx.mock
async def test_undecodable_file_is_skipped(settings):
    import io, tarfile, time
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in [("top/app/bad.py", b"\xff\xfe\x00bad"),
                           ("top/app/good.py", b"x = 1\n")]:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            info.mtime = int(time.time())
            tar.addfile(info, io.BytesIO(data))
    mock_repo(respx.mock, tar=buffer.getvalue())
    snapshot = await fetch_repo("octo/demo", settings)
    assert [f.path for f in snapshot.files] == ["app/good.py"]


@respx.mock
async def test_reads_other_languages_too(settings):
    mock_repo(respx.mock, files={
        "src/app.js": "function hi() { return 1; }\n",
        "src/Main.java": "class Main {}\n",
        "cmd/main.go": "package main\n",
        "src/app.rs": "fn main() {}\n",
        "README.md": "# hello",
        "data.csv": "a,b",
        "notebook.ipynb": "{}",
    })
    snapshot = await fetch_repo("octo/demo", settings)
    assert sorted(f.path for f in snapshot.files) == [
        "cmd/main.go", "src/Main.java", "src/app.js", "src/app.rs",
    ]
