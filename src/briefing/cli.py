import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from .core import empty_issue, cutoff_for, dump, settings, KST
from .collectors import collect_ecos, collect_fx, collect_market, ecos_rows
from .news import collect_news
from .render import render
from .verify import validate, live_readiness, failure_drill, VerificationError, require
from .github import GitHub
from .publish import publish, verify_public
from .http import RemoteError

SECRETS = ("ECOS_API_KEY", "EXIM_API_KEY", "KRX_API_KEY", "SUMMARIZER_API_KEY", "GH_PUBLISH_TOKEN")

def doctor():
    missing = [key for key in SECRETS if not os.environ.get(key)]
    require(not missing, "missing_secrets:" + ",".join(missing))
    cfg = settings()
    gh = GitHub()
    gh.api("GET", "/user")
    repo = gh.api("GET", f"/repos/{cfg['organization']}/{cfg['hub_repository']}")
    require(repo.get("permissions", {}).get("push") is True, "hub_write_permission_required")
    require(repo.get("default_branch") == "main", "main_default_branch_required")
    require(repo.get("private") is False, "public_hub_required_for_default_configuration")
    return {"secrets_present": True, "hub_readable_and_push_permission": True,
            "note": "Repository creation and Pages writes are proven only on actual publication."}

def build(args):
    cutoff = cutoff_for(args.date)
    if not args.demo:
        # Latest-only official APIs cannot reconstruct publication-time historical vintages.
        require(cutoff.date() == datetime.now(KST).date(), "historical_live_collection_not_supported")
    issue = empty_issue(cutoff, "demo" if args.demo else "live")
    if not args.demo:
        for collector in (collect_ecos, collect_fx, collect_market, collect_news):
            collector(issue, cutoff)
    issue["generated_at"] = datetime.now(KST).isoformat()
    report = validate(issue)
    output = Path(args.out)
    output.mkdir(parents=True, exist_ok=True)
    (output / "brief.json").write_text(dump(issue), encoding="utf-8")
    (output / "report.json").write_text(dump(report), encoding="utf-8")
    (output / "index.html").write_text(render(issue), encoding="utf-8")
    if args.require_live_ready:
        live_readiness(issue)
    return report

def main():
    parser = argparse.ArgumentParser(description="MorningBriefing collector, publisher and verifier")
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("build")
    b.add_argument("--demo", action="store_true", help="Offline empty preview; cannot publish")
    b.add_argument("--date")
    b.add_argument("--out", default="out")
    b.add_argument("--require-live-ready", action="store_true")
    commands.add_parser("doctor")
    commands.add_parser("ecos-catalog")
    commands.add_parser("failure-drill")
    official = commands.add_parser("official-data")
    official.add_argument("--out", default="out/official")
    official.add_argument("--days", type=int, default=45)
    archive = commands.add_parser("archive-official")
    archive.add_argument("--directory", default="out/official")
    archive.add_argument("--execute", action="store_true", help="Write a daily repository; default only previews")
    v = commands.add_parser("validate")
    v.add_argument("file")
    p = commands.add_parser("publish")
    p.add_argument("file")
    p.add_argument("--sha", required=True, help="Source commit SHA whose rehearsals passed")
    g = commands.add_parser("gate")
    g.add_argument("--sha", required=True)
    check = commands.add_parser("verify-public")
    check.add_argument("--date")
    check.add_argument("--attempts", type=int, default=1)
    alert = commands.add_parser("alert")
    alert.add_argument("--kind", choices=["publish", "monitor", "monitor-test", "quality", "official"], required=True)
    args = parser.parse_args()
    cfg = settings()
    repo = f"{cfg['organization']}/{cfg['hub_repository']}"
    try:
        if args.command == "build":
            result = build(args)
        elif args.command == "doctor":
            result = doctor()
        elif args.command == "ecos-catalog":
            result = ecos_rows("KeyStatisticList")
        elif args.command == "failure-drill":
            result = failure_drill()
        elif args.command == "official-data":
            from .official import collect, write_report
            data = collect(days=args.days)
            write_report(data,args.out)
            result = {"date":data["date"],"sources":data["sources"],"usable":data["usable"],
                      "both_sources_available":data["both_sources_available"]}
        elif args.command == "archive-official":
            from .archive import archive_official
            if args.execute:
                require(os.environ.get("DAILY_REPO_ENABLED") == "true", "DAILY_REPO_ENABLED_not_true")
                require(os.environ.get("GITHUB_REF") == "refs/heads/main", "daily_archive_requires_main")
                require(os.environ.get("GITHUB_EVENT_NAME") in {"schedule", "workflow_dispatch"},
                        "daily_archive_requires_scheduled_or_manual_run")
            result = archive_official(args.directory, execute=args.execute)
        elif args.command == "validate":
            result = validate(json.loads(Path(args.file).read_text()))
        elif args.command in {"gate", "publish"}:
            require(os.environ.get("PUBLISH_ENABLED") == "true", "PUBLISH_ENABLED_not_true")
            require(os.environ.get("GITHUB_REF") == "refs/heads/main", "publication_requires_main_branch")
            require(args.sha == os.environ.get("GITHUB_SHA"), "source_sha_must_match_running_workflow")
            require(bool(os.environ.get("MONITOR_TOKEN")), "MONITOR_TOKEN_missing")
            monitor = GitHub(os.environ["MONITOR_TOKEN"])
            monitor.successful_rehearsals(repo, args.sha)
            result = {"gate": "passed"}
            if args.command == "publish":
                result = publish(json.loads(Path(args.file).read_text()))
        elif args.command == "verify-public":
            require(1 <= args.attempts <= 12, "attempts_out_of_range")
            for attempt in range(args.attempts):
                try:
                    result = verify_public(args.date)
                    break
                except (RemoteError, VerificationError):
                    if attempt == args.attempts - 1:
                        raise
                    time.sleep(20)
        elif args.command == "alert":
            require(bool(os.environ.get("MONITOR_TOKEN")), "MONITOR_TOKEN_missing")
            monitor = GitHub(os.environ["MONITOR_TOKEN"])
            day = datetime.now(KST).date().isoformat()
            run_id = os.environ.get("GITHUB_RUN_ID", "")
            link = f"https://github.com/{repo}/actions/runs/{run_id}" if run_id.isdecimal() else f"https://github.com/{repo}/actions"
            title = f"MorningBriefing {args.kind} {day}"
            body = (f"브리핑 상태를 확인해 주세요.\n\n종류: `{args.kind}`\n\n한국 날짜: {day}\n\n실행 내역: {link}\n\n"
                    "실패한 단계와 report.json을 확인한 뒤 docs/RUNBOOK_KO.md에 따라 복구하세요. "
                    "새로운 발행이 확인되기 전에는 마지막 정상호를 유지합니다. 빈칸은 임의로 채우지 않습니다.")
            result = {"issue_url": monitor.alert(repo, title, body)}
        print(dump(result))
    except (RemoteError, VerificationError, RuntimeError, ValueError, KeyError, OSError, TypeError) as error:
        # Controlled error strings only. Never print API response bodies, request URLs or key-bearing traces.
        if isinstance(error, (RemoteError, VerificationError)) or (type(error) is RuntimeError):
            message = str(error)
        else:
            message = type(error).__name__
        print("MorningBriefing failed: " + message, file=sys.stderr)
        sys.exit(1)
