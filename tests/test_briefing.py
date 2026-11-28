import copy
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

from briefing.core import KST, ROOT, dump, empty_issue, cutoff_for, canonical_url, number
from briefing.http import RemoteError
from briefing.collectors import collect_fx, collect_market, collect_ecos
from briefing.news import parse_feed, summarize
from briefing.github import GitHub
from briefing.policy import excluded, valid_summary
from briefing.verify import validate, digest, failure_drill, live_readiness, VerificationError
from briefing.render import render
from briefing.publish import publish, verify_public

NOW = datetime(2026, 11, 28, 7, 5, tzinfo=KST)
CUTOFF = NOW.replace(minute=0)

def empty(mode="live"):
    return empty_issue(CUTOFF, mode)

def article(country="KR", publisher="뉴스사", url="https://news.example.com/a"):
    return {"country": country, "publisher": publisher, "url": url,
            "title": "Factory output rose 2 percent.", "excerpt": "Factory output rose 2 percent in the reported month.",
            "published_at": (CUTOFF - timedelta(hours=2)).isoformat(),
            "title_ko": "공장 생산 증가", "summary": "Factory output rose 2 percent.",
            "language": "ko" if country == "KR" else "fr" if country == "FR" else "en",
            "evidence": "Factory output rose 2 percent", "summary_basis": "RSS 발췌문"}

def populated():
    issue = empty()
    row = issue["metrics"][0]
    row.update(value=1.5, unit="%", as_of="20261127", source="TEST SOURCE",
               source_url="https://example.com/", method="TEST ONLY")
    return issue

class CoreTests(unittest.TestCase):
    def test_kst_rollover_and_cutoff(self):
        utc = datetime.fromisoformat("2026-11-27T22:03:00+00:00")
        self.assertEqual(cutoff_for(now=utc).isoformat(), "2026-11-28T07:00:00+09:00")

    def test_future_date_rejected(self):
        with self.assertRaises(ValueError):
            cutoff_for("2026-11-29", NOW)

    def test_non_finite_and_missing_never_zero(self):
        for value in (None, "", "-", "NaN", "inf"):
            self.assertIsNone(number(value))
        self.assertEqual(number("0"), 0)

    def test_link_tracking_removed(self):
        self.assertEqual(canonical_url("https://x.com/a?id=2&utm_source=r#top"), "https://x.com/a?id=2")
        self.assertIsNone(canonical_url("javascript:alert(1)"))

    def test_empty_issue_has_all_required_slots(self):
        report = validate(empty())
        self.assertEqual(len(empty()["metrics"]), 12)
        self.assertEqual(sum(len(v) for v in empty()["news"].values()), 25)
        self.assertEqual(report["quality"], "degraded")
        self.assertEqual(report["verified_metrics"], 0)

    def test_demo_cannot_publish(self):
        with self.assertRaises(VerificationError):
            validate(empty("demo"), publish=True)

    def test_metric_requires_source_and_time(self):
        issue = empty()
        issue["metrics"][0]["value"] = 1
        with self.assertRaises(VerificationError):
            validate(issue)

    def test_failure_drill_detects_missing_evidence(self):
        self.assertEqual(failure_drill()["detected"], "metric_provenance")

    def test_dead_providers_block_live_rehearsal(self):
        with self.assertRaises(VerificationError):
            live_readiness(empty())

class NewsTests(unittest.TestCase):
    def feed(self, date="Fri, 27 Nov 2026 20:00:00 +0000", url="https://news.example.com/a", title="Output rose"):
        return f'<rss><channel><item><title>{title}</title><link>{url}</link><pubDate>{date}</pubDate><description>Factory output rose in the reported month according to the official report.</description></item></channel></rss>'.encode()

    def parse(self, payload):
        return parse_feed(payload, {"country": "US", "publisher": "Publisher", "url": "https://example.com/rss", "hosts": ["example.com"]}, CUTOFF)

    def test_rss_metadata(self):
        rows = self.parse(self.feed())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["country"], "US")

    def test_future_and_undated_and_stale_rejected(self):
        for date in ("Sat, 28 Nov 2026 01:00:00 +0000", "", "Sun, 22 Nov 2026 20:00:00 +0000"):
            self.assertEqual(self.parse(self.feed(date)), [])

    def test_non_publisher_link_rejected(self):
        self.assertEqual(self.parse(self.feed(url="https://evil.test/a")), [])

    def test_policy_in_three_languages(self):
        for title in ("금리 전망", "목표주가 상향", "Analysts expect growth", "buy shares", "prévisions économiques", "Le PIB pourrait augmenter"):
            self.assertTrue(excluded(title))

    def test_rss_forecast_rejected_before_summary(self):
        self.assertEqual(self.parse(self.feed(title="Analysts forecast growth")), [])

    def test_new_numbers_and_unsupported_evidence_rejected(self):
        a = article("US")
        r = {**a, "include": True}
        self.assertTrue(valid_summary(r, a, "en"))
        r["summary"] = "Output rose 8 percent."
        self.assertFalse(valid_summary(r, a, "en"))
        r["summary"] = a["summary"]
        r["evidence"] = "A sentence absent from the source."
        self.assertFalse(valid_summary(r, a, "en"))

    def test_independent_verifier_can_reject_summary(self):
        a = article("US")
        with patch("briefing.news.completion", side_effect=[{**a, "include": True}, {"valid": False}]):
            self.assertIsNone(summarize(a))

    def test_domestic_publishers_must_differ(self):
        issue = empty()
        issue["news"]["KR"][:2] = [article(), article(url="https://news.example.com/b")]
        issue["news"]["KR"][1]["title"] += " Another report."
        with self.assertRaisesRegex(VerificationError, "domestic_publishers_not_distinct"):
            validate(issue)

    def test_wrong_global_language_rejected(self):
        issue = empty()
        issue["news"]["FR"][0] = article("FR")
        issue["news"]["FR"][0]["language"] = "en"
        with self.assertRaisesRegex(VerificationError, "article_country_language"):
            validate(issue)

class CollectorTests(unittest.TestCase):
    @patch.dict("os.environ", {"EXIM_API_KEY": "TEST-KEY"})
    def test_fx_holiday_and_previous_fixing(self):
        responses = [[], [{"result": 1, "cur_unit": "USD", "deal_bas_r": "1,300.00"}],
                     [{"result": 1, "cur_unit": "USD", "deal_bas_r": "1,310.00"}]]
        issue = empty()
        with patch("briefing.collectors.json_request", side_effect=responses) as fetch:
            collect_fx(issue, CUTOFF)
        row = next(r for r in issue["metrics"] if r["id"] == "USD")
        self.assertEqual(row["as_of"], "2026-11-26")
        self.assertEqual(row["previous_as_of"], "2026-11-25")
        self.assertEqual(row["change"], -10)
        self.assertIn("20261127", fetch.call_args_list[0].args[0])
        self.assertNotIn("TEST-KEY", dump(issue))

    @patch.dict("os.environ", {"EXIM_API_KEY": "TEST-KEY"})
    def test_fx_invalid_key_leaves_blank(self):
        issue = empty()
        with patch("briefing.collectors.json_request", return_value=[{"result": 3}]):
            collect_fx(issue, CUTOFF)
        self.assertIsNone(next(r for r in issue["metrics"] if r["id"] == "USD")["value"])

    @patch.dict("os.environ", {"KRX_API_KEY": "TEST-KEY"})
    def test_krx_matches_exact_index_and_returned_date(self):
        def response(url, **kwargs):
            date = url.split("basDd=")[1]
            index = "코스닥" if "kosdaq" in url else "코스피"
            return {"OutBlock_1": [{"IDX_NM": index, "BAS_DD": date, "CLSPRC_IDX": "2000"},
                                   {"IDX_NM": index + " 200", "BAS_DD": date, "CLSPRC_IDX": "10"}]}
        issue = empty()
        with patch("briefing.collectors.json_request", side_effect=response):
            collect_market(issue, CUTOFF)
        self.assertEqual(next(r for r in issue["metrics"] if r["id"] == "KOSPI")["value"], 2000)
        validate(issue)

    @patch.dict("os.environ", {"KRX_API_KEY": "TEST-KEY"})
    def test_krx_mismatched_date_rejected(self):
        issue = empty()
        with patch("briefing.collectors.json_request", return_value={"OutBlock_1": [{"IDX_NM": "코스피", "BAS_DD": "20000101", "CLSPRC_IDX": "2000"}]}):
            collect_market(issue, CUTOFF)
        self.assertIsNone(next(r for r in issue["metrics"] if r["id"] == "KOSPI")["value"])

    def test_ecos_index_not_mislabelled_as_inflation(self):
        rows = [{"KEYSTAT_NAME": "소비자물가지수", "UNIT_NAME": "2020=100", "DATA_VALUE": "120", "CYCLE": "202610"}]
        issue = empty()
        with patch("briefing.collectors.ecos_rows", side_effect=[rows, RemoteError(422)]):
            collect_ecos(issue, CUTOFF)
        self.assertIsNone(issue["metrics"][1]["value"])

    def test_ecos_cpi_yoy_uses_same_series_year_earlier(self):
        rows = [{"TIME": t, "DATA_VALUE": v, "ITEM_CODE1": "0", "ITEM_NAME1": "총지수", "UNIT_NAME": "2020=100"}
                for t, v in [("202610", "110"), ("202510", "100")]]
        issue = empty()
        with patch("briefing.collectors.ecos_rows", side_effect=[[], rows]):
            collect_ecos(issue, CUTOFF)
        self.assertEqual(issue["metrics"][1]["value"], 10)
        self.assertFalse(any(d.get("source") == "ECOS:inflation" for d in issue["diagnostics"]))

class MemoryGitHub:
    def __init__(self):
        self.repos = {}
        self.snapshots = {}
        self.commits = 0
        self.created = set()

    def api(self, method, path, body=None):
        return {"full_name": "MorningBriefing/morning-briefing"}

    def ensure_daily(self, org, name, manager):
        full = f"{org}/{name}"
        self.created.add(full)
        return {"full_name": full, "default_branch": "main"}

    def file(self, repo, path, ref):
        return self.snapshots[ref].get(path)

    def atomic_files(self, repo, branch, builder, message):
        old = self.repos.get((repo, branch))
        files = builder(old)
        state = {**(self.snapshots.get(old, {})), **files}
        self.commits += 1
        sha = f"sha{self.commits}"
        self.snapshots[sha] = state
        self.repos[(repo, branch)] = sha
        return sha

    def ensure_pages(self, repo, branch):
        return {"status": "built"}

class PublicationTests(unittest.TestCase):
    def test_all_empty_issue_never_replaces_existing_publication(self):
        gh = MemoryGitHub()
        with self.assertRaisesRegex(VerificationError, "all_providers_empty"):
            publish(empty(), gh)
        self.assertEqual(gh.commits, 0)

    def test_daily_create_is_idempotent(self):
        gh = GitHub("fake")
        repo = {"private": False, "archived": False, "description": "MorningBriefing managed by o/h"}
        with patch.object(gh, "maybe", side_effect=[None, repo]), patch.object(gh, "api", return_value=repo) as api:
            gh.ensure_daily("o", "brief-2026-11-28", "o/h")
            gh.ensure_daily("o", "brief-2026-11-28", "o/h")
        self.assertEqual(api.call_count, 1)

    def test_unrelated_daily_repo_is_not_overwritten(self):
        gh = GitHub("fake")
        with patch.object(gh, "maybe", return_value={"description": "other"}):
            with self.assertRaisesRegex(RuntimeError, "different_owner_marker"):
                gh.ensure_daily("o", "brief-2026-11-28", "o/h")

    def test_atomic_update_retries_conflict_without_force(self):
        gh = GitHub("fake")
        head = {"object": {"sha": "old"}}
        api_results = [{"tree": {"sha": "tree0"}}, {"sha": "tree1"}, {"sha": "commit1"}, RemoteError(422),
                       {"tree": {"sha": "tree2"}}, {"sha": "tree3"}, {"sha": "commit2"}, {}]
        with patch.object(gh, "maybe", return_value=head), patch.object(gh, "api", side_effect=api_results) as api:
            sha = gh.atomic_files("o/h", "gh-pages", lambda _: {"x": "value"}, "test")
        self.assertEqual(sha, "commit2")
        patches = [c for c in api.call_args_list if c.args[0] == "PATCH"]
        self.assertTrue(all(c.args[2]["force"] is False for c in patches))

    @patch("briefing.publish.datetime")
    def test_same_date_reuses_repo_and_archive_preserves_previous_issue(self, clock):
        clock.now.return_value = NOW - timedelta(days=1)
        gh = MemoryGitHub()
        first = populated()
        first["date"] = "2026-11-27"
        first["cutoff"] = (CUTOFF - timedelta(days=1)).isoformat()
        publish(first, gh)
        clock.now.return_value = NOW
        today = populated()
        publish(today, gh)
        today["metrics"][0]["value"] = 2.0
        publish(today, gh)
        self.assertEqual(len(gh.created), 2)
        hub = gh.snapshots[gh.repos[("MorningBriefing/morning-briefing", "gh-pages")]]
        self.assertEqual([x["date"] for x in json.loads(hub["archive.json"])], ["2026-11-28", "2026-11-27"])
        self.assertIn("issues/2026-11-27/index.html", hub)
        self.assertEqual(json.loads(hub["latest.json"])["content_sha256"], digest(today))

    def test_stale_public_page_detected(self):
        with patch("briefing.publish.json_request", return_value={"date": "2026-11-27"}):
            with self.assertRaisesRegex(VerificationError, "stale"):
                verify_public("2026-11-28", MemoryGitHub())

    @patch("briefing.publish.datetime")
    def test_public_roundtrip_verifies_home_archive_and_daily_commit(self, clock):
        clock.now.return_value = NOW
        gh = MemoryGitHub()
        issue = populated()
        publish(issue, gh)
        hub = gh.snapshots[gh.repos[("MorningBriefing/morning-briefing", "gh-pages")]]
        def remote_json(url):
            prefix = "https://morningbriefing.github.io/morning-briefing/"
            return json.loads(hub[url.removeprefix(prefix).split("?")[0]])
        with patch("briefing.publish.json_request", side_effect=remote_json), patch("briefing.publish.request", return_value=hub["index.html"].encode()):
            result = verify_public("2026-11-28", gh)
            self.assertTrue(result["valid"])
            bad = json.loads(hub["latest.json"])
            bad["content_sha256"] = "wrong"
            hub["latest.json"] = dump(bad)
            with self.assertRaisesRegex(VerificationError, "digest_mismatch"):
                verify_public("2026-11-28", gh)

    @patch("briefing.publish.datetime")
    def test_daily_write_failure_never_changes_hub(self, clock):
        clock.now.return_value = NOW
        gh = MemoryGitHub()
        with patch.object(gh, "atomic_files", side_effect=RemoteError(403)):
            with self.assertRaises(RemoteError):
                publish(populated(), gh)
        self.assertEqual(gh.repos, {})

    def test_foreign_pages_configuration_is_not_overwritten(self):
        gh = GitHub("fake")
        with patch.object(gh, "maybe", return_value={"build_type": "workflow"}), patch.object(gh, "api") as api:
            with self.assertRaisesRegex(RuntimeError, "pages_configuration_differs"):
                gh.ensure_pages("o/h", "gh-pages")
        api.assert_not_called()

    def test_gate_requires_both_live_and_failure_drill_same_sha(self):
        gh = GitHub("fake")
        runs = [{"head_sha": "x", "head_branch": "main", "event": "workflow_dispatch", "display_title": title}
                for title in ("live rehearsal", "failure-drill rehearsal")]
        with patch.object(gh, "api", return_value={"workflow_runs": runs}):
            gh.successful_rehearsals("o/h", "x")
            with self.assertRaises(RuntimeError):
                gh.successful_rehearsals("o/h", "y")

class MarkupTests(unittest.TestCase):
    def test_preview_is_safe_responsive_and_contains_exactly_25_article_slots(self):
        html = render(empty("demo"))
        HTMLParser().feed(html)
        self.assertEqual(html.count('class="story empty"'), 25)
        self.assertIn('role="tablist"', html)
        self.assertIn('lang="ko"', html)
        self.assertIn("미발행 미리보기", html)
        self.assertNotIn("4,915.68", html)

    def test_feed_html_is_escaped(self):
        issue = empty()
        a = article()
        a["publisher"] = '<img src=x onerror=alert(1)>'
        issue["news"]["KR"][0] = a
        html = render(issue)
        self.assertNotIn('<img src=x', html)
        self.assertIn('&lt;img', html)

if __name__ == "__main__":
    unittest.main()
