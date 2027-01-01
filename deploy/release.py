"""Deploys one commit to Render, checks the live site and, if the check fails, rolls back to the previous version.

Run by .github/workflows/ci.yml after every test has passed on main. Standard library only.

Environment: RENDER_API_KEY, RENDER_SERVICE_ID, SITE_URL, GITHUB_SHA.

Render itself keeps the old version running when a new one fails to build or start. This script covers the
other case: a version that starts but does not work.

No rollback across a database migration: the old code does not know the new schema version and could not start
(`alembic upgrade head` fails). The script then stops with an error, and a person decides.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = "https://api.render.com/v1"
IN_PROGRESS = {"created", "queued", "build_in_progress", "update_in_progress", "pre_deploy_in_progress"}
DEPLOY_MINUTES = 25
CHECK_ATTEMPTS, CHECK_PAUSE = 6, 15  # a new process may need a moment before it answers


class ReleaseError(Exception):
    pass


def http(method: str, url: str, body: dict | None = None, headers: dict | None = None) -> tuple[int, str]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Accept": "application/json", "Content-Type": "application/json", "User-Agent": "release-check",
        **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode(errors="replace")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        return 0, str(error)


class Render:
    def __init__(self, key: str, service: str) -> None:
        self.base, self.headers = f"{API}/services/{service}", {"Authorization": f"Bearer {key}"}

    def call(self, method: str, path: str, body: dict | None = None):
        status, text = http(method, self.base + path, body, self.headers)
        if not 200 <= status < 300:
            raise ReleaseError(f"Render answered {status} to {method} {path or '/'}")
        return json.loads(text) if text else {}

    def auto_deploys(self) -> bool:
        return self.call("GET", "").get("autoDeploy") == "yes"

    def live(self) -> dict | None:
        found = self.call("GET", "/deploys?status=live&limit=1")
        return found[0]["deploy"] if found else None

    def wait(self, deploy_id: str) -> str:
        """The final status of a deployment."""
        deadline = time.monotonic() + DEPLOY_MINUTES * 60
        while time.monotonic() < deadline:
            try:
                status = self.call("GET", f"/deploys/{deploy_id}")["status"]
            except ReleaseError as error:  # one failed question does not end a deployment
                print(f"  {error}; asking again")
            else:
                if status not in IN_PROGRESS:
                    return status
            time.sleep(10)
        return "timed out"


def site_problem(site: str, commit: str | None) -> str | None:
    """What is wrong with the live site, or None. Reads public pages only. `commit`: the version expected."""
    status, text = http("GET", f"{site}/api/v1/health")
    if status != 200:
        return f"health answered {status}"
    health = json.loads(text)
    if health.get("status") != "ok":
        return f"health says {health}"
    if commit and health.get("version") != commit:
        return f"the site runs version {health.get('version')}"
    status, text = http("GET", f"{site}/api/v1/meta/options")
    if status != 200 or not json.loads(text).get("degrees"):
        return f"reference data is missing ({status})"
    status, _ = http("GET", f"{site}/api/v1/students/me/profile")
    if status != 401:
        return f"a private page answered {status} without a login"
    status, text = http("GET", f"{site}/")
    if status != 200 or '<div id="root"' not in text:
        return f"the home page is broken ({status})"
    return None


def check_site(site: str, commit: str | None) -> str | None:
    problem = None
    for attempt in range(CHECK_ATTEMPTS):
        if attempt:
            time.sleep(CHECK_PAUSE)
        try:
            problem = site_problem(site, commit)
        except ValueError as error:  # not JSON
            problem = f"unreadable answer: {error}"
        if problem is None:
            return None
        print(f"  check {attempt + 1} of {CHECK_ATTEMPTS}: {problem}")
    return problem


def migrations_changed(old: str, new: str) -> bool:
    """True also when git cannot tell."""
    return subprocess.run(["git", "diff", "--quiet", old, new, "--", "backend/alembic/versions"]).returncode != 0


def release(render: Render, site: str, commit: str) -> None:
    if render.auto_deploys():
        raise ReleaseError("Render's Auto-Deploy is on, so Render deploys too. Turn it off in the service's settings.")
    previous = render.live()
    print(f"Deploying {commit[:7]}")
    started = render.call("POST", "/deploys", {"commitId": commit})
    deploy_id = started.get("id") or started.get("deploy", {}).get("id")
    if not deploy_id:
        raise ReleaseError("Render accepted the deployment but gave no ID; look at its dashboard")
    status = render.wait(deploy_id)
    if status != "live":
        raise ReleaseError(f"The deployment ended as '{status}'. Render keeps the previous version running.")

    problem = check_site(site, commit)
    if problem is None:
        print("The live site works.")
        return
    old_commit = ((previous or {}).get("commit") or {}).get("id")
    if not previous or not old_commit:
        raise ReleaseError(f"{problem}. There is no previous version to go back to.")
    if migrations_changed(old_commit, commit):
        raise ReleaseError(f"{problem}. NOT rolled back: this release changed the database schema, which the "
                           "previous version cannot use. Fix it with a new commit.")
    print(f"Rolling back to {old_commit[:7]}")
    back = render.call("POST", "/rollback", {"deployId": previous["id"]})
    status = render.wait(back["id"])
    after = check_site(site, None) if status == "live" else f"the rollback ended as '{status}'"
    raise ReleaseError(f"{problem}. " + (f"Rolled back to {old_commit[:7]}, but: {after}" if after else
                                         f"Rolled back to {old_commit[:7]}, which works."))


def main() -> int:
    try:
        release(Render(os.environ["RENDER_API_KEY"], os.environ["RENDER_SERVICE_ID"]),
                os.environ["SITE_URL"].rstrip("/"), os.environ["GITHUB_SHA"])
    except ReleaseError as error:
        print(f"::error::{error}")  # shown at the top of the GitHub run
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
