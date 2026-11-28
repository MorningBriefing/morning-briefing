import hashlib
import math
from datetime import datetime, timedelta
from .core import COUNTRIES, LANGUAGES, METRICS, dump, parsed_time, canonical_url
from .policy import excluded, valid_summary

class VerificationError(RuntimeError):
    pass

def require(condition, message):
    if not condition:
        raise VerificationError(message)

def digest(issue):
    return hashlib.sha256(dump(issue).encode()).hexdigest()

def validate(issue, publish=False):
    require(issue.get("schema_version") == 1, "schema_version")
    require(issue.get("mode") in {"live", "demo"}, "mode")
    if publish:
        require(issue["mode"] == "live", "demo_cannot_be_published")
    try:
        datetime.strptime(issue["date"], "%Y-%m-%d")
        cutoff = parsed_time(issue["cutoff"])
    except (KeyError, TypeError, ValueError):
        raise VerificationError("date_or_cutoff") from None
    require(cutoff is not None, "cutoff_timezone_required")
    from .core import KST
    require(cutoff.astimezone(KST).date().isoformat() == issue["date"], "cutoff_date")
    require([x.get("id") for x in issue.get("metrics", [])] == [x[0] for x in METRICS], "metric_slots")
    for row in issue["metrics"]:
        for field in ("value", "change", "change_percent"):
            val = row.get(field)
            require(val is None or (type(val) in (int, float) and math.isfinite(val)), "non_finite_metric")
        if row["value"] is not None:
            require(all(row.get(k) for k in ("as_of", "unit", "source", "source_url", "method")), "metric_provenance")
            require(canonical_url(row["source_url"]) is not None, "metric_source_url")
        else:
            require(row.get("change") is None and row.get("change_percent") is None, "change_without_value")
        if row.get("change") is not None or row.get("change_percent") is not None:
            require(bool(row.get("previous_as_of")), "missing_comparison_date")
    require(set(issue.get("news", {})) == set(COUNTRIES), "country_slots")
    urls, titles, korean_publishers = set(), set(), []
    for country, articles in issue["news"].items():
        require(isinstance(articles, list) and len(articles) == 5, "five_slots_per_country")
        for article in articles:
            if article is None:
                continue
            require(isinstance(article, dict), "invalid_article")
            require(all(article.get(k) for k in ("publisher", "published_at", "title", "excerpt", "summary_basis")), "article_provenance")
            require(article.get("country") == country and article.get("language") == LANGUAGES[country], "article_country_language")
            dt = parsed_time(article["published_at"])
            require(dt is not None and cutoff - timedelta(hours=48) <= dt <= cutoff, "article_publication_cutoff")
            url = canonical_url(article.get("url", ""))
            require(url is not None and url == article["url"] and url not in urls, "article_duplicate_or_unsafe_url")
            require(article["title"] not in titles, "duplicate_headline")
            candidate = {**article, "include": True}
            require(valid_summary(candidate, article, LANGUAGES[country]), "summary_policy_or_grounding")
            require(not excluded(article["title"] + " " + article["excerpt"]), "source_contains_excluded_content")
            urls.add(url)
            titles.add(article["title"])
            if country == "KR":
                korean_publishers.append(article["publisher"])
    require(len(korean_publishers) == len(set(korean_publishers)), "domestic_publishers_not_distinct")
    counts = {k: sum(a is not None for a in v) for k, v in issue["news"].items()}
    verified_metrics = sum(m["value"] is not None for m in issue["metrics"])
    missing = [m["id"] for m in issue["metrics"] if m["value"] is None]
    complete = not missing and all(v == 5 for v in counts.values())
    return {"valid": True, "quality": "complete" if complete else "degraded", "date": issue["date"],
            "verified_metrics": verified_metrics, "missing_metrics": missing, "articles": counts,
            "diagnostics": issue["diagnostics"], "content_sha256": digest(issue)}

def live_readiness(issue):
    report = validate(issue)
    # Missing individual observations/articles remain allowed, but a dead provider must be fixed before arming.
    require(issue["mode"] == "live", "live_rehearsal_requires_live_collection")
    values = {m["id"]: m["value"] for m in issue["metrics"]}
    for provider, ids in {"ECOS": ["base_rate", "inflation", "gdp", "unemployment"],
                          "EXIM": ["USD", "EUR", "JPY(100)", "CNH", "GBP", "AUD"],
                          "KRX": ["KOSPI", "KOSDAQ"]}.items():
        require(any(values[k] is not None for k in ids), f"provider_not_ready:{provider}")
    require(all(n >= 1 for n in report["articles"].values()), "news_or_summary_provider_not_ready")
    return report

def failure_drill():
    from .core import empty_issue, cutoff_for
    bad = empty_issue(cutoff_for())
    bad["metrics"][0]["value"] = 1.0
    try:
        validate(bad, publish=True)
    except VerificationError as error:
        require(str(error) == "metric_provenance", "unexpected_drill_error")
        return {"failure_drill": "passed", "detected": "metric_provenance", "remote_writes": 0}
    raise VerificationError("failure_drill_did_not_detect_missing_source")
