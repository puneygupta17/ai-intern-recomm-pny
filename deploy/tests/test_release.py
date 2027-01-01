"""deploy/release.py against a pretend Render and a pretend site: no network."""

from __future__ import annotations

import json

import pytest
import release as r

NEW, OLD = "b" * 40, "a" * 40
SITE = "https://site.example"


class World:
    """Answers release.http. `broken`: the new version starts but its health check fails."""

    def __init__(self, broken=False, build="live", auto="no", previous=True):
        self.broken, self.build, self.auto, self.previous = broken, build, auto, previous
        self.running, self.calls = OLD, []

    def http(self, method, url, body=None, headers=None):
        self.calls.append((method, url.replace(r.API, ""), body))
        path = url.split("/services/srv", 1)[-1]
        if url.startswith(SITE):
            return self.site(url[len(SITE):])
        assert headers == {"Authorization": "Bearer key"}
        if method == "POST" and path == "/deploys":
            if self.build == "live":
                self.running = NEW
            return 201, json.dumps({"id": "dep-new"})
        if method == "POST" and path == "/rollback":
            self.running = OLD
            return 201, json.dumps({"id": "dep-back"})
        if path.startswith("/deploys?"):
            deploy = {"id": "dep-old", "commit": {"id": OLD}, "status": "live"}
            return 200, json.dumps([{"deploy": deploy, "cursor": "x"}] if self.previous else [])
        if path.startswith("/deploys/"):
            return 200, json.dumps({"status": self.build if path.endswith("new") else "live"})
        return 200, json.dumps({"autoDeploy": self.auto})

    def site(self, path):
        if path == "/api/v1/health":
            bad = self.broken and self.running == NEW
            return 200, json.dumps({"status": "degraded" if bad else "ok", "version": self.running})
        if path == "/api/v1/meta/options":
            return 200, json.dumps({"degrees": [{"id": 1}]})
        return (401, "{}") if path.startswith("/api/") else (200, '<div id="root"></div>')

    def rolled_back(self):
        return [body for method, path, body in self.calls if path.endswith("/rollback")]


@pytest.fixture
def run(monkeypatch):
    def start(world, migrations=False):
        monkeypatch.setattr(r, "http", world.http)
        monkeypatch.setattr(r, "migrations_changed", lambda old, new: migrations)
        monkeypatch.setattr(r.time, "sleep", lambda _: None)
        r.release(r.Render("key", "srv"), SITE, NEW)
    return start


def test_a_working_version_stays(run):
    world = World()
    run(world)
    assert world.running == NEW and not world.rolled_back()
    assert ("POST", "/services/srv/deploys", {"commitId": NEW}) in world.calls


def test_a_broken_version_is_rolled_back_to_the_previous_deploy(run):
    world = World(broken=True)
    with pytest.raises(r.ReleaseError, match="Rolled back to aaaaaaa, which works"):
        run(world)
    assert world.rolled_back() == [{"deployId": "dep-old"}] and world.running == OLD


@pytest.mark.parametrize("world, migrations, message", [
    (World(broken=True), True, "NOT rolled back"),
    (World(broken=True, previous=False), False, "no previous version"),
    (World(build="build_failed"), False, "keeps the previous version"),
])
def test_no_rollback(run, world, migrations, message):
    with pytest.raises(r.ReleaseError, match=message):
        run(world, migrations)
    assert not world.rolled_back()


def test_nothing_is_deployed_while_render_deploys_by_itself(run):
    world = World(auto="yes")
    with pytest.raises(r.ReleaseError, match="Auto-Deploy"):
        run(world)
    assert not [c for c in world.calls if c[0] == "POST"]


def test_an_older_version_still_running_is_noticed(monkeypatch):
    world = World()
    monkeypatch.setattr(r, "http", world.http)
    assert "runs version" in r.site_problem(SITE, NEW) and r.site_problem(SITE, OLD) is None


def test_unknown_commits_count_as_changed_migrations():
    assert r.migrations_changed(OLD, NEW) is True
    assert r.migrations_changed("HEAD", "HEAD") is False
