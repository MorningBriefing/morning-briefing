"""Archive the verified two-source report into an idempotent daily repository."""
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from .core import KST, dump, parsed_time, settings
from .github import GitHub
from .verify import require

REPORT_FILES = ("snapshot.json", "analysis.md", "index.html", "ecos_catalog.csv", "rate_history.csv",
                "cpi_history.csv", "fx_history.csv", "macro.csv", "fx.csv")

def archive_official(directory, execute=False, gh=None, now=None):
    directory = Path(directory)
    now = now or datetime.now(KST)
    files = {}
    for name in REPORT_FILES:
        path = directory / name
        require(path.is_file() and not path.is_symlink(), "official_archive_file_missing:" + name)
        require(path.stat().st_size <= 4_000_000, "official_archive_file_too_large")
        files[name] = path.read_text(encoding="utf-8-sig")
    data = json.loads(files["snapshot.json"])
    require(data.get("schema_version") == 1 and data.get("kind") == "official-sources-only",
            "official_archive_schema_mismatch")
    require(data.get("usable") is True, "official_archive_no_verified_data")
    sources = data.get("sources", {})
    require(any(sources.get(key, {}).get("available") is True for key in ("ECOS", "EXIM")),
            "official_archive_no_verified_provider")
    collected = parsed_time(data.get("collected_at"))
    require(collected is not None and collected <= now, "official_archive_invalid_collection_time")
    require(data.get("date") == collected.astimezone(KST).date().isoformat() == now.date().isoformat(),
            "official_archive_requires_today")
    if os.environ.get("GITHUB_SHA"):
        require(data.get("source_commit") == os.environ["GITHUB_SHA"], "official_archive_source_commit_mismatch")
    cfg = settings()
    manager = f"{cfg['organization']}/{cfg['hub_repository']}"
    name = "brief-" + data["date"]
    repo = f"{cfg['organization']}/{name}"
    files[".morningbriefing.json"] = dump({"manager": manager, "schema_version": 1})
    files["README.md"] = (f"# {data['date']} 경제 브리핑\n\n"
                          "ECOS·한국수출입은행 공식 관측치와 기술통계입니다.\n\n"
                          f"[수집 프로그램](https://github.com/{manager}) · "
                          f"[최신 분석](https://github.com/{manager}/blob/main/data/official/latest/analysis.md)\n\n"
                          + files["analysis.md"].partition("\n")[2])
    result = {"dry_run": not execute, "repository": repo, "date": data["date"],
              "files": sorted(files), "file_count": len(files),
              "snapshot_sha256": hashlib.sha256(files["snapshot.json"].encode()).hexdigest()}
    if not execute:
        return result
    gh = gh or GitHub()
    info = gh.ensure_daily(cfg["organization"], name, manager)
    sha = gh.atomic_files(repo, info["default_branch"], lambda _: files,
                          "Archive verified official sources " + data["date"])
    saved = gh.file(repo, "snapshot.json", sha)
    require(saved is not None and hashlib.sha256(saved.encode()).hexdigest() == result["snapshot_sha256"],
            "official_archive_remote_verification_failed")
    result.update(commit=sha, url="https://github.com/" + repo, verified=True)
    return result
