from __future__ import annotations

import json

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from tests.conftest import SAMPLE_APP, SAMPLE_UTILS, make_tarball

API = "https://api.github.com"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models"

REPO_FILES = {"app/main.py": SAMPLE_APP, "app/tree.py": SAMPLE_UTILS, "README.md": "# hi"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("IP_SALT", "test-salt")
    monkeypatch.setenv("GEMINI_API_KEY", "server-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    from app import db
    from app.config import get_settings
    get_settings.cache_clear()
    db.reset_engine()

    from app.main import app
    with TestClient(app) as test_client:
        yield test_client

    db.reset_engine()
    get_settings.cache_clear()


def mock_github(mock, files=None, sha="sha1234567890", private=False, branch="main"):
    mock.get(f"{API}/repos/octo/demo").mock(
        return_value=httpx.Response(200, json={
            "private": private, "default_branch": branch, "size": 20,
        })
    )
    mock.get(f"{API}/repos/octo/demo/commits/{branch}").mock(
        return_value=httpx.Response(200, json={"sha": sha})
    )
    mock.get(f"{API}/repos/octo/demo/tarball/{sha}").mock(
        return_value=httpx.Response(200, content=make_tarball(files or REPO_FILES))
    )


def gemini_reply(payload: dict):
    return httpx.Response(200, json={
        "candidates": [{
            "content": {"parts": [
                {"text": "thinking about it", "thought": True},
                {"text": json.dumps(payload)},
            ]}
        }]
    })


def question_payload(function_ids, *, line_fiddle=False):
    return {"questions": [
        {
            "function_id": fid,
            "kind": "trace",
            "question": f"What happens in the code at {fid}?",
            "line_start": 99999 if line_fiddle else 1,
            "line_end": 99999 if line_fiddle else 2,
            "expected": ["point one", "point two"],
        }
        for fid in function_ids
    ]}


def mark_payload(count, score=8):
    return {
        "marks": [
            {"index": i, "score": score, "good": "good bit", "missing": "missing bit",
             "model_answer": "a strong answer"}
            for i in range(count)
        ],
        "summary": "Decent overall.",
        "study_next": ["transactions", "error handling"],
    }


# -- health -----------------------------------------------------------------

def test_health_reports_ai(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["ai_available"] is True
    assert body["model"] == "gemini-test"


# -- practice mode -----------------------------------------------------------

@respx.mock
def test_practice_interview_end_to_end(client):
    mock_github(respx.mock)
    start = client.post("/api/interviews", json={"repo_url": "https://github.com/octo/demo",
                                                 "practice": True})
    assert start.status_code == 200, start.text
    data = start.json()
    assert data["mode"] == "practice"
    assert data["submitted"] is False
    assert 3 <= len(data["questions"]) <= 10
    assert data["sha"] == "sha1234567890"

    # No AI was called at all.
    assert not [c for c in respx.calls if "generativelanguage" in str(c.request.url)]

    # Every question carries the real code and real line numbers.
    for question in data["questions"]:
        function = question["function"]
        assert function is not None
        assert function["line_start"] <= question["line_start"]
        assert question["line_end"] <= function["line_end"]
        assert function["source"]

    answers = ["my answer about the loop"] * len(data["questions"])
    submitted = client.post(f"/api/interviews/{data['id']}/submit", json={"answers": answers})
    assert submitted.status_code == 200
    result = submitted.json()["result"]
    assert result["ai_marked"] is False
    assert result["total"] is None             # practice mode invents no score
    assert result["answered"] == len(answers)
    assert all(item["checklist"] for item in result["items"])


@respx.mock
def test_practice_has_no_daily_limit(client):
    mock_github(respx.mock)
    for _ in range(5):
        response = client.post("/api/interviews",
                               json={"repo_url": "octo/demo", "practice": True})
        assert response.status_code == 200


# -- the expected-points guarantee -------------------------------------------

@respx.mock
def test_expected_is_never_sent_before_submission(client):
    mock_github(respx.mock)
    start = client.post("/api/interviews", json={"repo_url": "octo/demo", "practice": True})
    interview_id = start.json()["id"]

    for body in (start.text, client.get(f"/api/interviews/{interview_id}").text):
        assert "expected" not in body
        assert "checklist" not in body

    client.post(f"/api/interviews/{interview_id}/submit", json={"answers": ["a"] * 10})
    after = client.get(f"/api/interviews/{interview_id}").text
    assert "checklist" in after       # only now


@respx.mock
def test_ai_expected_is_never_sent_before_submission(client):
    mock_github(respx.mock)
    ids = None

    def questions_route(request):
        nonlocal ids
        body = json.loads(request.content)
        text = body["contents"][0]["parts"][0]["text"]
        ids = [line.split("function_id: ")[1].strip()
               for line in text.splitlines() if "function_id: " in line]
        return gemini_reply(question_payload(ids))

    respx.post(f"{GEMINI}/gemini-test:generateContent").mock(side_effect=questions_route)
    start = client.post("/api/interviews", json={"repo_url": "octo/demo"})
    assert start.status_code == 200, start.text
    assert "point one" not in start.text
    assert "expected" not in start.text


# -- a full AI interview ------------------------------------------------------

def setup_ai(mock, *, score=8, line_fiddle=False):
    calls = {"questions": 0, "marks": 0}

    def handler(request):
        body = json.loads(request.content)
        text = body["contents"][0]["parts"][0]["text"]
        if "Write exactly" in text:
            calls["questions"] += 1
            ids = [line.split("function_id: ")[1].strip()
                   for line in text.splitlines() if line.startswith("--- function_id: ")]
            return gemini_reply(question_payload(ids, line_fiddle=line_fiddle))
        calls["marks"] += 1
        count = text.count("--- index: ")
        return gemini_reply(mark_payload(count, score=score))

    mock.post(f"{GEMINI}/gemini-test:generateContent").mock(side_effect=handler)
    return calls


@respx.mock
def test_full_ai_interview(client):
    mock_github(respx.mock)
    calls = setup_ai(respx.mock)

    start = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()
    count = len(start["questions"])
    assert start["mode"] == "ai"

    answers = [f"answer {i}" for i in range(count)]
    result = client.post(f"/api/interviews/{start['id']}/submit",
                         json={"answers": answers}).json()["result"]

    assert result["ai_marked"] is True
    assert result["total"] == 8 * count          # worked out in Python
    assert result["out_of"] == count * 10
    assert result["study_next"] == ["transactions", "error handling"]
    assert len(result["items"]) == count
    # Exactly two AI calls for the whole interview.
    assert calls == {"questions": 1, "marks": 1}


@respx.mock
def test_scores_above_ten_are_cut_and_blanks_score_zero(client):
    mock_github(respx.mock)
    calls = {"n": 0}

    def handler(request):
        text = json.loads(request.content)["contents"][0]["parts"][0]["text"]
        if "Write exactly" in text:
            ids = [line.split("function_id: ")[1].strip()
                   for line in text.splitlines() if line.startswith("--- function_id: ")]
            return gemini_reply(question_payload(ids))
        count = text.count("--- index: ")
        marks = mark_payload(count)
        marks["marks"][0]["score"] = 87          # far too high
        marks["marks"][1]["score"] = -5          # below zero
        marks["marks"][2]["score"] = 10          # but the answer is blank
        return gemini_reply(marks)

    respx.post(f"{GEMINI}/gemini-test:generateContent").mock(side_effect=handler)

    start = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()
    count = len(start["questions"])
    answers = ["ok"] * count
    answers[2] = "   "                            # blank but for whitespace

    items = client.post(f"/api/interviews/{start['id']}/submit",
                        json={"answers": answers}).json()["result"]["items"]
    assert items[0]["score"] == 10
    assert items[1]["score"] == 0
    assert items[2]["score"] == 0


@respx.mock
def test_line_numbers_are_pulled_back_inside_the_function(client):
    mock_github(respx.mock)
    setup_ai(respx.mock, line_fiddle=True)
    start = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()
    for question in start["questions"]:
        function = question["function"]
        assert function["line_start"] <= question["line_start"] <= function["line_end"]
        assert function["line_start"] <= question["line_end"] <= function["line_end"]


@respx.mock
def test_unknown_function_ids_are_dropped(client):
    mock_github(respx.mock)

    def handler(request):
        text = json.loads(request.content)["contents"][0]["parts"][0]["text"]
        if "Write exactly" in text:
            ids = [line.split("function_id: ")[1].strip()
                   for line in text.splitlines() if line.startswith("--- function_id: ")]
            payload = question_payload(ids[:4] + ["made/up.py:1", "also/fake.py:9"])
            return gemini_reply(payload)
        return gemini_reply(mark_payload(text.count("--- index: ")))

    respx.post(f"{GEMINI}/gemini-test:generateContent").mock(side_effect=handler)
    start = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()
    assert len(start["questions"]) == 4
    assert all(q["function"] is not None for q in start["questions"])


@respx.mock
def test_submitting_twice_returns_the_first_result(client):
    mock_github(respx.mock)
    calls = setup_ai(respx.mock)
    start = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()
    count = len(start["questions"])

    first = client.post(f"/api/interviews/{start['id']}/submit",
                        json={"answers": ["first try"] * count}).json()
    second = client.post(f"/api/interviews/{start['id']}/submit",
                         json={"answers": ["totally different"] * count}).json()

    assert first["result"] == second["result"]
    assert second["answers"] == ["first try"] * count
    assert calls["marks"] == 1          # the AI was not asked twice


# -- AI failure ---------------------------------------------------------------

@respx.mock
def test_marking_failure_leaves_the_interview_open(client):
    mock_github(respx.mock)
    state = {"fail": False}

    def handler(request):
        text = json.loads(request.content)["contents"][0]["parts"][0]["text"]
        if "Write exactly" in text:
            ids = [line.split("function_id: ")[1].strip()
                   for line in text.splitlines() if line.startswith("--- function_id: ")]
            return gemini_reply(question_payload(ids))
        if state["fail"]:
            return httpx.Response(500, json={"error": "boom"})
        return gemini_reply(mark_payload(text.count("--- index: ")))

    respx.post(f"{GEMINI}/gemini-test:generateContent").mock(side_effect=handler)
    start = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()
    count = len(start["questions"])

    state["fail"] = True
    failed = client.post(f"/api/interviews/{start['id']}/submit",
                         json={"answers": ["x"] * count})
    assert failed.status_code == 502
    assert failed.json()["code"] == "ai_unavailable"

    # Nothing was saved, so the student can hand in again.
    still_open = client.get(f"/api/interviews/{start['id']}").json()
    assert still_open["submitted"] is False
    assert "result" not in still_open

    state["fail"] = False
    retried = client.post(f"/api/interviews/{start['id']}/submit",
                          json={"answers": ["x"] * count})
    assert retried.status_code == 200
    assert retried.json()["result"]["ai_marked"] is True


@respx.mock
def test_a_skipped_answer_is_an_error_not_a_guess(client):
    mock_github(respx.mock)

    def handler(request):
        text = json.loads(request.content)["contents"][0]["parts"][0]["text"]
        if "Write exactly" in text:
            ids = [line.split("function_id: ")[1].strip()
                   for line in text.splitlines() if line.startswith("--- function_id: ")]
            return gemini_reply(question_payload(ids))
        count = text.count("--- index: ")
        payload = mark_payload(count)
        payload["marks"] = payload["marks"][:-1]        # one answer unmarked
        return gemini_reply(payload)

    respx.post(f"{GEMINI}/gemini-test:generateContent").mock(side_effect=handler)
    start = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()
    count = len(start["questions"])
    response = client.post(f"/api/interviews/{start['id']}/submit",
                           json={"answers": ["x"] * count})
    assert response.status_code == 502
    assert client.get(f"/api/interviews/{start['id']}").json()["submitted"] is False


@respx.mock
def test_retry_once_on_503(client):
    mock_github(respx.mock)
    attempts = {"n": 0}

    def handler(request):
        text = json.loads(request.content)["contents"][0]["parts"][0]["text"]
        if "Write exactly" in text:
            attempts["n"] += 1
            if attempts["n"] == 1:
                return httpx.Response(503, json={"error": "overloaded"})
            ids = [line.split("function_id: ")[1].strip()
                   for line in text.splitlines() if line.startswith("--- function_id: ")]
            return gemini_reply(question_payload(ids))
        return gemini_reply(mark_payload(text.count("--- index: ")))

    respx.post(f"{GEMINI}/gemini-test:generateContent").mock(side_effect=handler)
    assert client.post("/api/interviews", json={"repo_url": "octo/demo"}).status_code == 200
    assert attempts["n"] == 2


# -- caching ------------------------------------------------------------------

@respx.mock
def test_questions_are_reused_for_the_same_commit(client):
    mock_github(respx.mock)
    calls = setup_ai(respx.mock)

    first = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()
    second = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()

    assert calls["questions"] == 1                 # written once for this commit
    assert first["id"] != second["id"]
    assert [q["question"] for q in first["questions"]] == \
           [q["question"] for q in second["questions"]]


@respx.mock
def test_a_new_commit_writes_new_questions(client):
    mock_github(respx.mock, sha="sha_one")
    calls = setup_ai(respx.mock)
    client.post("/api/interviews", json={"repo_url": "octo/demo"})

    respx.mock.clear()
    mock_github(respx.mock, sha="sha_two")
    setup_ai(respx.mock)
    second = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()
    assert second["sha"] == "sha_two"


# -- limits and keys -----------------------------------------------------------

@respx.mock
def test_daily_limit_on_the_server_key(client, monkeypatch):
    monkeypatch.setenv("DAILY_AI_INTERVIEWS", "2")
    from app.config import get_settings
    get_settings.cache_clear()
    mock_github(respx.mock)
    setup_ai(respx.mock)
    assert client.post("/api/interviews", json={"repo_url": "octo/demo"}).status_code == 200
    assert client.post("/api/interviews", json={"repo_url": "octo/demo"}).status_code == 200
    third = client.post("/api/interviews", json={"repo_url": "octo/demo"})
    assert third.status_code == 429
    assert third.json()["code"] == "daily_limit"
    assert "own Gemini key" in third.json()["message"]
    get_settings.cache_clear()


@respx.mock
def test_ten_interviews_are_allowed_by_default(client):
    mock_github(respx.mock)
    setup_ai(respx.mock)
    for attempt in range(10):
        response = client.post("/api/interviews", json={"repo_url": "octo/demo"})
        assert response.status_code == 200, f"attempt {attempt + 1}: {response.text}"
    assert client.post("/api/interviews",
                       json={"repo_url": "octo/demo"}).status_code == 429


@respx.mock
def test_own_key_is_used_for_that_request_only_and_skips_the_limit(client):
    mock_github(respx.mock)
    seen_keys = []

    def handler(request):
        seen_keys.append(request.headers.get("x-goog-api-key"))
        text = json.loads(request.content)["contents"][0]["parts"][0]["text"]
        if "Write exactly" in text:
            ids = [line.split("function_id: ")[1].strip()
                   for line in text.splitlines() if line.startswith("--- function_id: ")]
            return gemini_reply(question_payload(ids))
        return gemini_reply(mark_payload(text.count("--- index: ")))

    respx.post(f"{GEMINI}/gemini-test:generateContent").mock(side_effect=handler)

    for _ in range(4):
        response = client.post("/api/interviews", json={"repo_url": "octo/demo"},
                               headers={"X-Gemini-Key": "visitor-key"})
        assert response.status_code == 200

    assert seen_keys and all(key == "visitor-key" for key in seen_keys)

    # It is never stored anywhere.
    from app.db import Interview, session_scope
    session = session_scope()
    try:
        rows = session.query(Interview).all()
        blob = json.dumps([
            {"q": r.questions, "a": r.answers, "res": r.result, "repo": r.repo}
            for r in rows
        ])
        assert "visitor-key" not in blob
        assert all(r.uses_server_key == 0 for r in rows)
    finally:
        session.close()


@respx.mock
def test_rejected_key(client):
    mock_github(respx.mock)
    respx.post(f"{GEMINI}/gemini-test:generateContent").mock(
        return_value=httpx.Response(401, json={"error": "API key not valid"})
    )
    response = client.post("/api/interviews", json={"repo_url": "octo/demo"},
                           headers={"X-Gemini-Key": "nonsense"})
    assert response.status_code == 401
    assert response.json()["code"] == "key_rejected"


@respx.mock
def test_ai_rate_limit(client):
    mock_github(respx.mock)
    respx.post(f"{GEMINI}/gemini-test:generateContent").mock(
        return_value=httpx.Response(429, json={"error": "quota"})
    )
    response = client.post("/api/interviews", json={"repo_url": "octo/demo"})
    assert response.json()["code"] == "ai_limit"


def test_no_server_key_and_no_own_key(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    from app.config import get_settings
    get_settings.cache_clear()
    response = client.post("/api/interviews", json={"repo_url": "octo/demo"})
    assert response.status_code == 503
    assert response.json()["code"] == "ai_unavailable"
    get_settings.cache_clear()


# -- repo errors ----------------------------------------------------------------

@respx.mock
def test_private_repo_is_refused(client):
    mock_github(respx.mock, private=True)
    response = client.post("/api/interviews", json={"repo_url": "octo/demo",
                                                    "practice": True})
    assert response.status_code == 403
    assert response.json()["code"] == "repo_private"


@respx.mock
def test_repo_with_no_readable_source(client):
    mock_github(respx.mock, files={
        "README.md": "# hi", "data.csv": "a,b", "notes.ipynb": "{}",
    })
    response = client.post("/api/interviews", json={"repo_url": "octo/demo",
                                                    "practice": True})
    assert response.status_code == 422
    assert response.json()["code"] == "no_source"
    assert "JavaScript" in response.json()["message"]


JS_APP = """const express = require("express");
const app = express();

app.post("/bookings", async (req, res) => {
  const beds = await countFreeBeds(req.body.roomId);
  if (beds <= 0) {
    throw new Error("No beds left");
  }
  const record = { room: req.body.roomId };
  try {
    await saveBooking(record);
  } catch (err) {
    return res.status(400).json({ error: "bad" });
  }
  return res.json(record);
});

function countFreeBeds(roomId) {
  let total = 0;
  for (const bed of loadBeds(roomId)) {
    if (bed.free) { total += 1; }
  }
  return total;
}

function saveBooking(record) {
  if (!record) { throw new Error("empty"); }
  return db.insert(record);
}

function loadBeds(roomId) {
  const rows = db.query("SELECT id, free FROM beds WHERE room_id = ?", roomId);
  return rows.map((row) => ({ id: row[0], free: row[1] }));
}
"""


@respx.mock
def test_a_javascript_repository_works_end_to_end(client):
    """The whole point of multi-language support: a repo with no Python."""
    mock_github(respx.mock, files={"src/server.js": JS_APP, "package.json": "{}"})
    start = client.post("/api/interviews",
                        json={"repo_url": "octo/demo", "practice": True})
    assert start.status_code == 200, start.text
    data = start.json()
    assert len(data["questions"]) >= 3

    for question in data["questions"]:
        function = question["function"]
        assert function is not None
        assert function["path"].endswith(".js")
        assert function["source"]
        assert function["line_start"] <= question["line_start"]

    names = [t["name"] for t in data["topics"]]
    assert any("JavaScript" in name for name in names)
    assert any("Express" in name for name in names)

    answers = ["It handles the booking request."] * len(data["questions"])
    result = client.post(f"/api/interviews/{data['id']}/submit",
                         json={"answers": answers}).json()["result"]
    assert result["answered"] == len(answers)


@respx.mock
def test_a_mixed_language_repository(client):
    mock_github(respx.mock, files={
        "src/server.js": JS_APP,
        "app/main.py": SAMPLE_APP,
        "app/tree.py": SAMPLE_UTILS,
    })
    data = client.post("/api/interviews",
                       json={"repo_url": "octo/demo", "practice": True}).json()
    paths = {q["function"]["path"] for q in data["questions"]}
    assert any(p.endswith(".js") for p in paths)
    assert any(p.endswith(".py") for p in paths)


@respx.mock
def test_repo_too_small_for_an_interview(client):
    mock_github(respx.mock, files={"app/main.py": "def hi():\n    return 1\n"})
    response = client.post("/api/interviews", json={"repo_url": "octo/demo",
                                                    "practice": True})
    assert response.status_code == 422
    assert response.json()["code"] == "too_small"
    assert "isn't enough code here" in response.json()["message"]


def test_bad_link(client):
    response = client.post("/api/interviews", json={"repo_url": "https://gitlab.com/a/b",
                                                    "practice": True})
    assert response.status_code == 400
    assert response.json()["code"] == "bad_link"


@respx.mock
def test_repo_not_found(client):
    respx.get(f"{API}/repos/octo/demo").mock(return_value=httpx.Response(404, json={}))
    response = client.post("/api/interviews", json={"repo_url": "octo/demo",
                                                    "practice": True})
    assert response.status_code == 404
    assert response.json()["code"] == "repo_not_found"


def test_unknown_interview(client):
    response = client.get("/api/interviews/deadbeef")
    assert response.status_code == 404
    assert response.json()["code"] == "interview_not_found"


# -- privacy ---------------------------------------------------------------------

@respx.mock
def test_ip_addresses_are_stored_only_as_hashes(client):
    mock_github(respx.mock)
    client.post("/api/interviews", json={"repo_url": "octo/demo", "practice": True},
                headers={"X-Forwarded-For": "203.0.113.42"})
    from app.db import Interview, session_scope
    session = session_scope()
    try:
        row = session.query(Interview).first()
        assert row is not None
        assert "203.0.113" not in row.visitor_hash
        assert len(row.visitor_hash) == 64
    finally:
        session.close()


@respx.mock
def test_a_blank_answer_is_never_praised(client):
    """The model sometimes writes "you attempted the question" for a blank
    answer. Python overrides it."""
    mock_github(respx.mock)

    def handler(request):
        text = json.loads(request.content)["contents"][0]["parts"][0]["text"]
        if "Write exactly" in text:
            ids = [line.split("function_id: ")[1].strip()
                   for line in text.splitlines() if line.startswith("--- function_id: ")]
            return gemini_reply(question_payload(ids))
        count = text.count("--- index: ")
        payload = mark_payload(count)
        payload["marks"][0]["good"] = "You attempted the question."
        payload["marks"][0]["missing"] = "A little more detail."
        return gemini_reply(payload)

    respx.post(f"{GEMINI}/gemini-test:generateContent").mock(side_effect=handler)
    start = client.post("/api/interviews", json={"repo_url": "octo/demo"}).json()
    count = len(start["questions"])
    answers = [""] + ["a real answer"] * (count - 1)

    first = client.post(f"/api/interviews/{start['id']}/submit",
                        json={"answers": answers}).json()["result"]["items"][0]
    assert first["score"] == 0
    assert "attempted" not in first["good"]
    assert "blank" in first["good"]


# -- topics to revise ------------------------------------------------------

@respx.mock
def test_topics_come_from_what_the_repo_imports(client):
    mock_github(respx.mock, files={
        "app/main.py": SAMPLE_APP,          # imports fastapi
        "app/tree.py": SAMPLE_UTILS,
    })
    data = client.post("/api/interviews",
                       json={"repo_url": "octo/demo", "practice": True}).json()
    names = [t["name"] for t in data["topics"]]
    assert any("FastAPI" in name for name in names)
    assert len(names) == len(set(names))
    for topic in data["topics"]:
        assert topic["docs_url"].startswith("https://")
        # Video links are searches, never a claim that a given video exists.
        assert topic["watch_url"].startswith("https://www.youtube.com/results?")
        assert topic["why"]


@respx.mock
def test_topics_reflect_what_the_code_does(client):
    mock_github(respx.mock, files={"app/main.py": SAMPLE_APP})
    data = client.post("/api/interviews",
                       json={"repo_url": "octo/demo", "practice": True}).json()
    names = " ".join(t["name"] for t in data["topics"]).lower()
    # SAMPLE_APP runs SQL, raises, catches and uses async.
    assert "transaction" in names
    assert "asyncio" in names


@respx.mock
def test_topics_are_still_there_on_the_report(client):
    mock_github(respx.mock)
    start = client.post("/api/interviews",
                        json={"repo_url": "octo/demo", "practice": True}).json()
    client.post(f"/api/interviews/{start['id']}/submit",
                json={"answers": ["x"] * len(start["questions"])})
    after = client.get(f"/api/interviews/{start['id']}").json()
    assert after["topics"] == start["topics"]
    assert after["topics"]


@respx.mock
def test_daily_limit_follows_the_setting(client, monkeypatch):
    monkeypatch.setenv("DAILY_AI_INTERVIEWS", "3")
    from app.config import get_settings
    get_settings.cache_clear()
    mock_github(respx.mock)
    setup_ai(respx.mock)
    for _ in range(3):
        assert client.post("/api/interviews",
                           json={"repo_url": "octo/demo"}).status_code == 200
    blocked = client.post("/api/interviews", json={"repo_url": "octo/demo"})
    assert blocked.status_code == 429
    assert "your 3 AI interviews" in blocked.json()["message"]
    get_settings.cache_clear()


def test_allowed_origins_tolerate_trailing_slashes(monkeypatch):
    """A browser never sends a trailing slash, so one here must not block it."""
    from app.config import Settings

    monkeypatch.setenv(
        "ALLOWED_ORIGINS",
        "https://defendmyrepo.vercel.app/, http://localhost:3000 ,",
    )
    assert Settings().allowed_origins == [
        "https://defendmyrepo.vercel.app",
        "http://localhost:3000",
    ]


@pytest.mark.asyncio
async def test_ai_call_gives_up_inside_its_budget(monkeypatch):
    """A serverless host kills the request at a fixed wall clock, so the
    retry loop must stop first rather than be cut off with nothing to say."""
    import httpx
    import respx

    from app import ai
    from app.errors import AiUnavailable

    monkeypatch.setattr(ai, "BUDGET_SECONDS", 1.0)

    with respx.mock:
        route = respx.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "test-model:generateContent"
        ).mock(return_value=httpx.Response(503, json={"error": "busy"}))

        with pytest.raises(AiUnavailable):
            await ai._call_gemini(
                "prompt", {"type": "object"},
                api_key="k", model="test-model",
            )

    # With a one second budget it must not have burned all four attempts.
    assert route.call_count < ai.ATTEMPTS
