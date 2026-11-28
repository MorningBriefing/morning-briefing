import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from briefing.core import KST
from briefing.official import collect, fx_analysis, summarize_series, safe_series, write_report

class OfficialTests(unittest.TestCase):
    def test_fx_comparison_uses_actual_observation_dates(self):
        rows=[{"date":"2026-11-25","currency":"USD","value":1310},
              {"date":"2026-11-27","currency":"USD","value":1300}]
        result=fx_analysis(rows)[0]
        self.assertEqual(result["as_of"],"2026-11-27")
        self.assertEqual(result["previous_as_of"],"2026-11-25")
        self.assertEqual(result["change"],-10)
        self.assertEqual(result["window"]["observations"],2)
        self.assertIsNone(fx_analysis([])[0]["latest"])

    def test_series_does_not_compare_different_base_units(self):
        rows=[{"period":"202501","value":100,"unit":"2020=100"},
              {"period":"202601","value":101,"unit":"2025=100"}]
        summary=summarize_series(rows)
        self.assertEqual(summary["observations"],1)
        self.assertEqual(summary["change"],0)

    def test_wrong_item_and_nonfinite_values_are_excluded(self):
        rows=[{"ITEM_CODE1":"bad","TIME":"202601","DATA_VALUE":"3"},
              {"ITEM_CODE1":"0","TIME":"202601","DATA_VALUE":"NaN"}]
        self.assertEqual(safe_series(rows,"0"),[])

    @patch.dict("os.environ",{},clear=True)
    def test_two_source_mode_needs_no_pat_or_summary_key(self):
        with patch("briefing.official.json_request") as request:
            data=collect(datetime(2026,11,28,18,tzinfo=KST),days=2)
        self.assertFalse(data["usable"])
        self.assertFalse(data["sources"]["ECOS"]["key_present"])
        request.assert_not_called()

    @patch.dict("os.environ",{"ECOS_API_KEY":"private-test-key","EXIM_API_KEY":"private-test-key"},clear=True)
    def test_keys_not_written_into_two_source_report(self):
        catalog=[{"KEYSTAT_NAME":"한국은행 기준금리","DATA_VALUE":"1.5","UNIT_NAME":"%","CYCLE":"20261127"}]
        def ecos(service,*args,**kwargs):
            return catalog if service=="KeyStatisticList" else []
        def fx(day,key):
            return day.isoformat(),[{"date":day.isoformat(),"currency":"USD","value":1300,"unit":"원","source":"TEST"}],None
        with patch("briefing.official.ecos_rows",side_effect=ecos), patch("briefing.collectors.ecos_rows",return_value=[]), patch("briefing.official.fx_day",side_effect=fx):
            data=collect(datetime(2026,11,28,18,tzinfo=KST),days=2)
        self.assertTrue(data["both_sources_available"])
        self.assertNotIn("private-test-key",json.dumps(data))
        with tempfile.TemporaryDirectory() as folder:
            write_report(data,folder)
            self.assertTrue((Path(folder)/"analysis.md").is_file())
            self.assertNotIn("private-test-key",(Path(folder)/"snapshot.json").read_text())

if __name__=="__main__": unittest.main()
