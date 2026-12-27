"""Open or update the pull request for a Proxmox VE API change.

    python3 scripts/pve_api/publish.py pve-api-out

Takes what check.py wrote and, with the workflow's own token, keeps one pull request open:

* none open: a new branch with the new copy, and a pull request;
* one open for an older change: another commit on it (never a force push, so commits you added
  stay) and a new title and description;
* one open for this very change, or you closed one without merging it: nothing.

It goes through GitHub's API and not `git push`, so the commits are signed by GitHub, as the
default branch's rules ask, and no credentials reach the checkout. Standard library only: this is
the job that can write.
"""

from __future__ import annotations

import base64
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from typing import Any

BRANCH = "automation/pve-api-"
FILE = "scripts/pve_api/pve-api.json"
SETTING = (
    "GitHub Actions isn't allowed to open pull requests in this repository. Turn on Settings > "
    "Actions > General > Workflow permissions > Allow GitHub Actions to create and approve pull "
    "requests, then run this workflow again"
)


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


class GitHub:
    def __init__(self) -> None:
        self.repo = os.environ["GITHUB_REPOSITORY"]
        self._base = f"{os.environ.get('GITHUB_API_URL', 'https://api.github.com')}/repos/{self.repo}"
        self._token = os.environ["GITHUB_TOKEN"]

    def call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        request = urllib.request.Request(
            self._base + path,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {self._token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            try:
                message = str(json.load(e).get("message"))
            except (ValueError, AttributeError):
                message = e.reason
            raise ApiError(e.code, message) from e


def our_pulls(github: GitHub) -> list[dict[str, Any]]:
    """This workflow's pull requests, open and closed, among the 500 latest."""
    found = []
    for page in range(1, 6):
        batch = github.call("GET", f"/pulls?state=all&sort=created&direction=desc&per_page=100&page={page}")
        found += [
            p
            for p in batch
            if p["head"]["ref"].startswith(BRANCH)
            and (p["head"]["repo"] or {}).get("full_name") == github.repo
        ]
        if len(batch) < 100:
            break
    return found


def commit(github: GitHub, parent: str, content: bytes, message: str) -> str:
    """A commit on `parent` with the new copy. Naming no author lets GitHub sign it."""
    blob = github.call(
        "POST", "/git/blobs", {"content": base64.b64encode(content).decode(), "encoding": "base64"}
    )
    base = github.call("GET", f"/git/commits/{parent}")["tree"]["sha"]
    entry = {"path": FILE, "mode": "100644", "type": "blob", "sha": blob["sha"]}
    tree = github.call("POST", "/git/trees", {"base_tree": base, "tree": [entry]})
    made = github.call(
        "POST", "/git/commits", {"message": message, "tree": tree["sha"], "parents": [parent]}
    )
    return str(made["sha"])


def publish(github: GitHub, change: pathlib.Path, base_sha: str, run_url: str) -> str:
    """Do what the module says. Returns a line saying what that was."""
    result = json.loads((change / "result.json").read_text("utf-8"))
    title, digest = result["title"], result["digest"]
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("result.json has no usable digest")
    content = (change / "pve-api.json").read_bytes()
    marker = f"<!-- pve-api-digest: {digest} -->"
    report = (change / "report.md").read_text("utf-8")
    body = f"{report}\n---\nOpened by the [Proxmox VE API check]({run_url}).\n{marker}\n"

    pulls = our_pulls(github)
    opened = next((p for p in pulls if p["state"] == "open"), None)
    if opened and marker in (opened["body"] or ""):
        return f"#{opened['number']} already has this change"
    if opened:
        sha = commit(github, opened["head"]["sha"], content, title)
        github.call(
            "PATCH", f"/git/refs/heads/{opened['head']['ref']}", {"sha": sha, "force": False}
        )
        github.call("PATCH", f"/pulls/{opened['number']}", {"title": title, "body": body})
        return f"Updated #{opened['number']}"
    declined = next(
        (p for p in pulls if not p["merged_at"] and marker in (p["body"] or "")), None
    )
    if declined:
        return f"#{declined['number']} had this change and was closed without merging; leaving it"

    branch = BRANCH + digest[:12]
    sha = commit(github, base_sha, content, title)
    try:
        github.call("POST", "/git/refs", {"ref": f"refs/heads/{branch}", "sha": sha})
    except ApiError as e:
        # An earlier run got this far and could not open the pull request. Same digest, same API.
        if e.status != 422 or "already exists" not in str(e):
            raise
    try:
        made = github.call(
            "POST", "/pulls", {"title": title, "body": body, "head": branch, "base": "main"}
        )
    except ApiError as e:
        if e.status == 403 and "not permitted to create" in str(e):
            raise PermissionError(SETTING) from e
        raise
    return f"Opened #{made['number']}"


def main() -> int:
    run_url = "{GITHUB_SERVER_URL}/{GITHUB_REPOSITORY}/actions/runs/{GITHUB_RUN_ID}".format(**os.environ)
    try:
        print(publish(GitHub(), pathlib.Path(sys.argv[1]), os.environ["GITHUB_SHA"], run_url))
    except (ApiError, PermissionError) as e:
        print("::error title=Proxmox VE API check::" + " ".join(str(e).split()))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
