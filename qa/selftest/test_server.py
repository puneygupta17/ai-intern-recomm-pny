"""Tests of the dashboard's HTTP API, with a fake runner: python -m pytest qa/selftest/test_server.py"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as qa_run  # noqa: E402
from server.app import create_app  # noqa: E402

SUITES = [{"id": "ml", "name": "ML"}, {"id": "smoke", "name": "Smoke"}]
RESULT = {"suite": "ml", "status": "passed", "counts": {"total": 1}, "tests": [{"id": "t"}]}
POST = {"X-QA-Dashboard": "1"}


class FakeRunner:
    """Records calls and starts nothing."""

    def __init__(self) -> None:
        self.started: list[list[str]] = []
        self.cancelled: list[list[str] | None] = []

    def start(self, ids: list[str]) -> list[str]:
        self.started.append(ids)
        return ids

    def cancel(self, ids: list[str] | None = None) -> None:
        self.cancelled.append(ids)

    def state(self) -> dict:
        return {"active": bool(self.started), "suites": {}}

    def log(self, suite_id: str, offset: int = 0) -> dict:
        return {"text": suite_id, "offset": offset}

    def results(self) -> dict[str, dict]:
        return {"ml": RESULT}

    def history(self, limit: int = 200) -> list[dict]:
        return [{"suite": "ml"}]


@pytest.fixture()
def runner() -> FakeRunner:
    return FakeRunner()


@pytest.fixture()
def client(runner: FakeRunner, tmp_path: Path) -> TestClient:
    web, shots = tmp_path / "web", tmp_path / "shots"
    web.mkdir()
    shots.mkdir()
    (web / "index.html").write_text("<h1>QA</h1>")
    (shots / "ok.png").write_bytes(b"png")
    (shots / "notes.txt").write_text("private")
    (tmp_path / "secret.png").write_bytes(b"secret")
    (shots / "link.png").symlink_to(tmp_path / "secret.png")
    (tmp_path / "open.json").write_text('[{"id": "uat"}]')
    app = create_app(runner, SUITES, lambda results: [{"id": "TC-001", "seen": list(results)}], 8090,
                     web, shots, tmp_path / "open.json")
    return TestClient(app, base_url="http://127.0.0.1:8090")


def test_overview_has_results_without_tests(client: TestClient) -> None:
    body = client.get("/api/overview").json()
    assert [s["id"] for s in body["suites"]] == ["ml", "smoke"]
    assert body["suites"][0]["result"]["status"] == "passed"
    assert "tests" not in body["suites"][0]["result"]
    assert body["suites"][1]["result"] is None
    assert body["state"]["active"] is False


def test_read_endpoints(client: TestClient) -> None:
    assert client.get("/api/state").json() == {"active": False, "suites": {}}
    assert client.get("/api/results/ml").json() == RESULT
    assert client.get("/api/logs/ml?offset=5").json() == {"text": "ml", "offset": 5}
    assert client.get("/api/history").json() == {"items": [{"suite": "ml"}]}
    assert client.get("/api/testcases").json() == {"items": [{"id": "TC-001", "seen": ["ml"]}]}
    assert client.get("/api/open-items").json() == {"items": [{"id": "uat"}]}


@pytest.mark.parametrize("path", ["/api/results/smoke", "/api/results/nope", "/api/logs/nope", "/api/nope"])
def test_missing_things_are_404_in_the_error_shape(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_run_and_cancel(client: TestClient, runner: FakeRunner) -> None:
    response = client.post("/api/run", json={"suites": ["ml"]}, headers=POST)
    assert response.status_code == 202
    assert response.json()["active"] is True
    client.post("/api/run", json={"suites": []}, headers=POST)
    assert runner.started == [["ml"], ["ml", "smoke"]]
    assert client.post("/api/cancel", json={"suites": []}, headers=POST).status_code == 202
    assert runner.cancelled == [["ml", "smoke"]]


@pytest.mark.parametrize("body", [{"suites": ["nope"]}, {"suites": "ml"}])
def test_bad_body_is_422_in_the_error_shape(client: TestClient, runner: FakeRunner, body: dict) -> None:
    response = client.post("/api/run", json=body, headers=POST)
    assert response.status_code == 422
    assert set(response.json()["error"]) == {"code", "message"}
    assert runner.started == []


def test_post_needs_the_dashboard_header(client: TestClient, runner: FakeRunner) -> None:
    assert client.post("/api/run", json={"suites": []}).status_code == 403
    assert client.post("/api/cancel", json={"suites": []}).status_code == 403
    assert runner.started == runner.cancelled == []


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1", "127.0.0.1:9999", "localhost.evil.example:8090"])
def test_other_hosts_are_refused(client: TestClient, host: str) -> None:
    assert client.get("/", headers={"Host": host}).status_code == 403
    assert client.get("/api/state", headers={"Host": host}).status_code == 403


def test_localhost_is_allowed(client: TestClient) -> None:
    assert client.get("/api/state", headers={"Host": "localhost:8090"}).status_code == 200


def test_security_headers_and_no_cors(client: TestClient) -> None:
    page = client.get("/", headers={"Origin": "https://evil.example"})
    api = client.get("/api/state", headers={"Origin": "https://evil.example"})
    assert page.text == "<h1>QA</h1>"
    assert api.headers["cache-control"] == "no-store"
    for response in (page, api):
        assert "default-src 'self'" in response.headers["content-security-policy"]
        assert response.headers["x-content-type-options"] == "nosniff"
        assert "access-control-allow-origin" not in response.headers


def test_screenshots_only_by_plain_name(client: TestClient) -> None:
    ok = client.get("/api/screenshots/ok.png")
    assert (ok.status_code, ok.content, ok.headers["content-type"]) == (200, b"png", "image/png")
    for name in ("..%2Fsecret.png", "%2E%2E/secret.png", "..%5Csecret.png", "link.png", "notes.txt", "none.png"):
        assert client.get(f"/api/screenshots/{name}").status_code == 404, name


@pytest.mark.parametrize(("owner", "ours"), [(str(os.getpid()), True), ("1", False)])
def test_only_our_own_site_is_stopped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, owner: str, ours: bool) -> None:
    monkeypatch.setattr(qa_run.qa_env, "PID", tmp_path / "server.pid")
    assert qa_run.started_site() is False
    process = subprocess.Popen([sys.executable, "-c", "print(1, flush=True); input()"], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, env={**os.environ, qa_run.OWNER: owner})
    try:
        process.stdout.readline()  # wait until Python runs
        (tmp_path / "server.pid").write_text(str(process.pid))
        assert qa_run.started_site() is ours
    finally:
        process.communicate(b"\n")
