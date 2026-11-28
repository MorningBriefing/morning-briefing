import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from briefing.archive import archive_official, REPORT_FILES
from briefing.core import KST, dump
from briefing.verify import VerificationError

NOW = datetime(2026, 11, 28, 18, tzinfo=KST)

class ArchiveGitHub:
    def __init__(self):
        self.repos = set()
        self.snapshots = {}
        self.count = 0
    def ensure_daily(self, org, name, manager):
        self.repos.add(org + "/" + name)
        return {"default_branch":"main"}
    def atomic_files(self, repo, branch, builder, message):
        self.count += 1
        sha = "commit" + str(self.count)
        self.snapshots[sha] = builder(None)
        return sha
    def file(self, repo, name, ref):
        return self.snapshots[ref][name]

class ArchiveTests(unittest.TestCase):
    def report(self, directory):
        data={"schema_version":1,"kind":"official-sources-only","date":"2026-11-28",
              "collected_at":(NOW-timedelta(minutes=1)).isoformat(),"usable":True,
              "source_commit":"code-sha","sources":{"ECOS":{"available":True},"EXIM":{"available":True}}}
        for name in REPORT_FILES:
            (Path(directory)/name).write_text(dump(data) if name=="snapshot.json" else "report",encoding="utf-8")
        return data

    @patch.dict("os.environ",{},clear=True)
    def test_preview_never_opens_github_or_needs_token(self):
        with tempfile.TemporaryDirectory() as directory:
            self.report(directory)
            with patch("briefing.archive.GitHub") as factory:
                result=archive_official(directory,now=NOW)
            factory.assert_not_called()
            self.assertTrue(result["dry_run"])
            self.assertEqual(result["repository"],"MorningBriefing/brief-2026-11-28")

    @patch.dict("os.environ",{},clear=True)
    def test_same_date_is_reused_and_contents_verified(self):
        gh=ArchiveGitHub()
        with tempfile.TemporaryDirectory() as directory:
            self.report(directory)
            result=archive_official(directory,execute=True,gh=gh,now=NOW)
            again=archive_official(directory,execute=True,gh=gh,now=NOW)
        self.assertEqual(len(gh.repos),1)
        self.assertTrue(result["verified"] and again["verified"])
        self.assertIn("README.md",gh.snapshots[result["commit"]])

    @patch.dict("os.environ",{},clear=True)
    def test_unverified_empty_data_never_creates_repo(self):
        gh=ArchiveGitHub()
        with tempfile.TemporaryDirectory() as directory:
            data=self.report(directory);data["usable"]=False
            (Path(directory)/"snapshot.json").write_text(dump(data))
            with self.assertRaisesRegex(VerificationError,"no_verified_data"):
                archive_official(directory,execute=True,gh=gh,now=NOW)
        self.assertEqual(gh.repos,set())

    @patch.dict("os.environ",{},clear=True)
    def test_old_or_future_snapshot_cannot_be_archived_as_today(self):
        with tempfile.TemporaryDirectory() as directory:
            self.report(directory)
            with self.assertRaisesRegex(VerificationError,"requires_today"):
                archive_official(directory,now=NOW+timedelta(days=1))
            with self.assertRaisesRegex(VerificationError,"invalid_collection_time"):
                archive_official(directory,now=NOW-timedelta(hours=1))

    @patch.dict("os.environ",{"GITHUB_SHA":"different-code"},clear=True)
    def test_source_commit_must_match_running_code(self):
        with tempfile.TemporaryDirectory() as directory:
            self.report(directory)
            with self.assertRaisesRegex(VerificationError,"source_commit_mismatch"):
                archive_official(directory,now=NOW)

    @patch.dict("os.environ",{},clear=True)
    def test_extra_files_and_credentials_are_not_archived(self):
        gh=ArchiveGitHub()
        with tempfile.TemporaryDirectory() as directory:
            self.report(directory)
            (Path(directory)/".env").write_text("SECRET=test")
            result=archive_official(directory,execute=True,gh=gh,now=NOW)
        self.assertNotIn(".env",result["files"])

    @patch.dict("os.environ",{},clear=True)
    def test_remote_content_mismatch_is_a_failure(self):
        gh=ArchiveGitHub()
        with tempfile.TemporaryDirectory() as directory:
            self.report(directory)
            with patch.object(gh,"file",return_value="tampered"):
                with self.assertRaisesRegex(VerificationError,"remote_verification_failed"):
                    archive_official(directory,execute=True,gh=gh,now=NOW)

    def test_missing_report_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(VerificationError,"file_missing"):
                archive_official(directory,now=NOW)

if __name__ == "__main__": unittest.main()
