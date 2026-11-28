import json
from datetime import datetime
from .core import dump, settings, KST
from .github import GitHub
from .render import render, site_url
from .verify import validate, digest, require
from .http import json_request, request

def publish(issue, gh=None):
    report = validate(issue, publish=True)
    require(report["verified_metrics"] + sum(report["articles"].values()) > 0, "all_providers_empty_keep_previous_issue")
    now = datetime.now(KST)
    require(issue["date"] == now.date().isoformat() and now.hour >= 7, "publish_only_today_after_0700_kst")
    cfg = settings()
    org, hub_name, branch = cfg["organization"], cfg["hub_repository"], cfg["pages_branch"]
    hub = f"{org}/{hub_name}"
    gh = gh or GitHub()
    gh.api("GET", f"/repos/{hub}")
    daily = gh.ensure_daily(org, "brief-" + issue["date"], hub)
    daily_repo = daily["full_name"]
    marker = {"manager": hub, "schema_version": 1}
    daily_files = {"brief.json": dump(issue), "index.html": render(issue), "report.json": dump(report),
                   ".morningbriefing.json": dump(marker), "README.md": f"# {issue['date']} 경제 브리핑\n\n[최신호와 과거호]({site_url()})\n\n이 저장소는 `{hub}`에서 관리합니다. 같은 날짜 재실행은 이 저장소를 갱신합니다.\n"}
    daily_sha = gh.atomic_files(daily_repo, daily["default_branch"], lambda _: daily_files,
                               "Publish economic briefing " + issue["date"])

    def hub_files(head):
        if head:
            existing_marker = gh.file(hub, ".morningbriefing.json", head)
            require(existing_marker is not None and json.loads(existing_marker) == marker,
                    "existing_pages_branch_has_different_owner_marker")
        old_archive = gh.file(hub, "archive.json", head) if head else None
        archive = json.loads(old_archive) if old_archive else []
        require(isinstance(archive, list), "invalid_existing_archive")
        entry = {"date": issue["date"], "repository": daily_repo, "repository_commit": daily_sha,
                 "quality": report["quality"], "content_sha256": digest(issue)}
        archive = [x for x in archive if x["date"] != issue["date"]] + [entry]
        archive.sort(key=lambda x: x["date"], reverse=True)
        latest_date = archive[0]["date"]
        latest_issue = issue if latest_date == issue["date"] else json.loads(gh.file(hub, f"issues/{latest_date}/brief.json", head))
        latest_report = validate(latest_issue)
        # A whole issue, archive and latest pointer become visible in one ref update.
        return {f"issues/{issue['date']}/index.html": render(issue, archive),
                f"issues/{issue['date']}/brief.json": dump(issue),
                "index.html": render(latest_issue, archive), "archive.json": dump(archive),
                "latest.json": dump({"date": latest_date, "path": f"issues/{latest_date}/", "content_sha256": digest(latest_issue)}),
                "health.json": dump({"date": latest_date, "quality": latest_report["quality"], "content_sha256": digest(latest_issue)}),
                ".nojekyll": "", ".morningbriefing.json": dump(marker)}

    hub_sha = gh.atomic_files(hub, branch, hub_files, "Publish hub " + issue["date"])
    gh.ensure_pages(hub, branch)
    return {"date": issue["date"], "url": site_url(), "daily_repository": daily_repo,
            "daily_commit": daily_sha, "hub_commit": hub_sha, "quality": report["quality"]}

def verify_public(expected_date=None, gh=None):
    expected_date = expected_date or datetime.now(KST).date().isoformat()
    base = site_url()
    # Cache-busting avoids accepting a stale CDN response after republishing the same date.
    suffix = "?check=" + str(int(datetime.now().timestamp()))
    latest = json_request(base + "latest.json" + suffix)
    require(latest.get("date") == expected_date, "latest_issue_missing_or_stale")
    issue = json_request(base + f"issues/{expected_date}/brief.json" + suffix)
    report = validate(issue, publish=True)
    require(report["date"] == expected_date and latest.get("content_sha256") == digest(issue), "public_content_digest_mismatch")
    html = request(base + suffix).decode()
    require(f'content="{digest(issue)}"' in html, "homepage_does_not_match_latest_issue")
    archive = json_request(base + "archive.json" + suffix)
    matches = [x for x in archive if x.get("date") == expected_date]
    require(len(matches) == 1 and matches[0].get("content_sha256") == digest(issue), "archive_entry_missing_or_duplicate")
    health = json_request(base + "health.json" + suffix)
    require(health.get("date") == expected_date and health.get("content_sha256") == digest(issue), "health_pointer_mismatch")
    gh = gh or GitHub()
    cfg = settings()
    repo = f"{cfg['organization']}/brief-{expected_date}"
    remote = gh.file(repo, "brief.json", matches[0]["repository_commit"])
    require(remote is not None and digest(json.loads(remote)) == digest(issue), "daily_repository_mismatch")
    return report
