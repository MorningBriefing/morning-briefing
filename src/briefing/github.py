import base64
import json
import os
import re
from urllib.parse import quote
from .http import json_request, RemoteError

class GitHub:
    def __init__(self, token=None):
        self.token = token or os.environ.get("GH_PUBLISH_TOKEN")
        if not self.token:
            raise RuntimeError("GH_PUBLISH_TOKEN_missing")

    def api(self, method, path, body=None):
        return json_request("https://api.github.com" + path, method=method, body=body,
                            headers={"Authorization": "Bearer " + self.token,
                                     "Accept": "application/vnd.github+json",
                                     "X-GitHub-Api-Version": "2022-11-28"}, limit=12_000_000)

    def maybe(self, path):
        try:
            return self.api("GET", path)
        except RemoteError as error:
            if error.status == 404:
                return None
            raise

    def file(self, repo, path, ref):
        obj = self.maybe(f"/repos/{repo}/contents/{quote(path, safe='/')}?ref={quote(ref, safe='')}")
        if obj is None:
            return None
        if obj.get("encoding") != "base64":
            raise RuntimeError("unsupported_remote_file")
        return base64.b64decode(obj["content"]).decode("utf-8")

    def atomic_files(self, repo, branch, builder, message):
        """One Git tree/commit/ref update; non-force ref rejection causes a fresh merge."""
        for attempt in range(3):
            ref = self.maybe(f"/repos/{repo}/git/ref/heads/{branch}")
            head = ref["object"]["sha"] if ref else None
            previous = self.api("GET", f"/repos/{repo}/git/commits/{head}") if head else None
            files = builder(head)
            entries = [{"path": path, "mode": "100644", "type": "blob", "content": content}
                       for path, content in sorted(files.items())]
            body = {"tree": entries}
            if previous:
                body["base_tree"] = previous["tree"]["sha"]
            tree = self.api("POST", f"/repos/{repo}/git/trees", body)
            if previous and tree["sha"] == previous["tree"]["sha"]:
                return head
            commit = self.api("POST", f"/repos/{repo}/git/commits", {
                "message": message, "tree": tree["sha"], "parents": [head] if head else []})
            try:
                if head:
                    self.api("PATCH", f"/repos/{repo}/git/refs/heads/{branch}", {"sha": commit["sha"], "force": False})
                else:
                    self.api("POST", f"/repos/{repo}/git/refs", {"ref": f"refs/heads/{branch}", "sha": commit["sha"]})
                return commit["sha"]
            except RemoteError as error:
                if error.status not in (409, 422) or attempt == 2:
                    raise
        raise RuntimeError("concurrent_update_failed")

    def ensure_daily(self, org, name, manager):
        if not re.fullmatch(r"brief-\d{4}-\d{2}-\d{2}", name):
            raise ValueError("invalid_daily_name")
        repo = f"{org}/{name}"
        existing = self.maybe(f"/repos/{repo}")
        if existing is None:
            try:
                existing = self.api("POST", f"/orgs/{org}/repos", {
                    "name": name, "description": "MorningBriefing managed by " + manager,
                    "private": False, "auto_init": True, "has_issues": False,
                    "has_wiki": False, "has_projects": False})
            except RemoteError as error:
                # A concurrent creator or timed-out create may have already succeeded.
                existing = self.maybe(f"/repos/{repo}")
                if existing is None:
                    raise error
        if existing.get("private") or existing.get("archived"):
            raise RuntimeError("daily_repository_not_writable_public")
        if existing.get("description") != "MorningBriefing managed by " + manager:
            raise RuntimeError("existing_daily_repository_has_different_owner_marker")
        return existing

    def ensure_pages(self, repo, branch):
        site = self.maybe(f"/repos/{repo}/pages")
        if site is None:
            return self.api("POST", f"/repos/{repo}/pages", {"build_type": "legacy", "source": {"branch": branch, "path": "/"}})
        if site.get("build_type", "legacy") != "legacy" or site.get("source") != {"branch": branch, "path": "/"}:
            raise RuntimeError("existing_pages_configuration_differs")
        return site

    def successful_rehearsals(self, repo, sha):
        found = set()
        for page in range(1, 6):
            result = self.api("GET", f"/repos/{repo}/actions/workflows/rehearsal.yml/runs?status=success&head_sha={sha}&per_page=100&page={page}")
            runs = result.get("workflow_runs", [])
            for run in runs:
                if run.get("head_sha") == sha and run.get("head_branch") == "main" and run.get("event") == "workflow_dispatch":
                    found.add(run.get("display_title"))
            if len(runs) < 100:
                break
        if not {"live rehearsal", "failure-drill rehearsal"} <= found:
            raise RuntimeError("successful_live_and_failure_drill_rehearsals_required_for_this_commit")

    def alert(self, repo, title, body):
        for page in range(1, 6):
            issues = self.api("GET", f"/repos/{repo}/issues?state=open&per_page=100&page={page}")
            for issue in issues:
                if issue.get("title") == title:
                    return issue["html_url"]
            if len(issues) < 100:
                break
        return self.api("POST", f"/repos/{repo}/issues", {"title": title, "body": body})["html_url"]
