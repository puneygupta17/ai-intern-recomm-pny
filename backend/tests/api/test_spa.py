"""One-container hosting: the API process also serves the built React app (design §10.2)."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app


@pytest.fixture
def site(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<title>home</title>")
    (dist / "assets" / "app-1a2b.js").write_text("run()")
    (tmp_path / "secret.txt").write_text("secret")
    with TestClient(create_app(get_settings().model_copy(update={"frontend_dist": dist}))) as client:
        yield client


@pytest.mark.parametrize("path", ["/", "/recommendations", "/admin/users/5", "/reset-password?token=abc"])
def test_pages_get_index_html_with_security_headers(site, path):
    r = site.get(path)
    assert r.status_code == 200 and "home" in r.text and r.headers["cache-control"] == "no-cache"
    assert "script-src 'self'" in r.headers["content-security-policy"] and r.headers["x-frame-options"] == "DENY"
    assert r.headers["strict-transport-security"] == "max-age=31536000"


def test_assets_are_cached_and_a_missing_one_is_404(site):
    r = site.get("/assets/app-1a2b.js")
    assert r.text == "run()" and "max-age=31536000" in r.headers["cache-control"]
    assert site.get("/assets/old-9z.js").status_code == 404


def test_the_api_still_answers_and_unknown_api_paths_are_json(site):
    assert site.get("/api/v1/health").json()["db"] == "ok"
    r = site.get("/api/v1/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_files_outside_the_folder_are_never_served(site):
    assert "secret" not in site.get("/%2e%2e/secret.txt").text


def test_the_site_is_not_served_by_default(client):
    assert client.get("/").status_code == 404
