#!/usr/bin/env python3
"""Offline tests for scripts/eda_log_scan.py.

Run: python3 -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import eda_log_scan  # noqa: E402

SAMPLE = """\
INFO: synthesis started
WARNING: unused pin clk2
Critical Warning: timing constraint missing
ERROR: module foo not found
WNS: -0.123 ns  TNS: -1.456 ns
Timing requirements not met: timing violation detected
INFO: done
"""


class TestScanLog(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.NamedTemporaryFile(
            "w", suffix=".log", delete=False)
        tmp.write(SAMPLE)
        tmp.close()
        self.path = tmp.name

    def test_counts_and_no_double_count(self):
        result = eda_log_scan.scan_log(self.path)
        self.assertEqual(result["lines"], 7)
        # "Critical Warning" is an error only, not also a warning.
        self.assertEqual(result["counts"],
                         {"error": 2, "warning": 1, "slack": 1,
                          "timing_fail": 1})

    def test_limit_caps_samples_not_counts(self):
        result = eda_log_scan.scan_log(self.path, limit=1)
        self.assertEqual(result["counts"]["error"], 2)
        self.assertEqual(len(result["hits"]["error"]), 1)

    def test_negative_limit_rejected(self):
        with self.assertRaises(ValueError):
            eda_log_scan.scan_log(self.path, limit=-1)

    def test_fail_on_error_exit_code(self):
        with redirect_stdout(StringIO()):
            self.assertEqual(eda_log_scan.main([self.path]), 0)
            self.assertEqual(
                eda_log_scan.main([self.path, "--fail-on-error"]), 1)

    def test_json_output(self):
        buf = StringIO()
        with redirect_stdout(buf):
            self.assertEqual(eda_log_scan.main([self.path, "--json"]), 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["counts"]["error"], 2)

    def test_worst_slack_values_extracted(self):
        result = eda_log_scan.scan_lines(SAMPLE.splitlines(True) + [
            "WNS: 0.042 ns  TNS: 0.000 ns\n",
            "slack (MET) 0.5\n",
        ])
        self.assertEqual(result["slack_min"], {"wns": -0.123, "tns": -1.456})

    def test_slack_scientific_notation_and_same_line_repeats(self):
        result = eda_log_scan.scan_lines([
            "WNS: 0.042 ns  WNS: -1.2e-3 ns\n",
            "TNS=-2.5E-1 ns\n",
        ])
        self.assertEqual(result["slack_min"],
                         {"wns": -0.0012, "tns": -0.25})

    def test_zero_summary_lines_do_not_trip_gates(self):
        result = eda_log_scan.scan_lines([
            "Error: 0\n",
            "0 error found in design\n",
            "Warning: 0\n",
            "ERROR: real failure\n",
            "WARNING: real warning\n",
        ])
        self.assertEqual(result["counts"]["error"], 1)
        self.assertEqual(result["counts"]["warning"], 1)

    def test_no_slack_values_is_none(self):
        result = eda_log_scan.scan_lines(["INFO: ok\n"])
        self.assertEqual(result["slack_min"], {"wns": None, "tns": None})

    def test_stdin_and_fail_on_warning(self):
        import io
        from unittest import mock
        with mock.patch.object(sys, "stdin", io.StringIO(SAMPLE)), \
                redirect_stdout(StringIO()):
            self.assertEqual(eda_log_scan.main(["-", "--fail-on-warning"]), 1)
        with mock.patch.object(sys, "stdin", io.StringIO("INFO: ok\n")), \
                redirect_stdout(StringIO()):
            self.assertEqual(eda_log_scan.main(["-", "--fail-on-warning"]), 0)

    def test_missing_file_exit_2(self):
        self.assertEqual(eda_log_scan.main(["/nonexistent/nope.log"]), 2)


    def test_negative_slack_trips_fail_on_error(self):
        import io
        from unittest import mock
        with mock.patch.object(sys, "stdin",
                               io.StringIO("WNS -0.12 ns  TNS -1.5 ns\n")), \
                redirect_stdout(StringIO()):
            self.assertEqual(eda_log_scan.main(["-", "--fail-on-error"]), 1)
        with mock.patch.object(sys, "stdin",
                               io.StringIO("WNS 0.12 ns  TNS 0 ns\n")), \
                redirect_stdout(StringIO()):
            self.assertEqual(eda_log_scan.main(["-", "--fail-on-error"]), 0)

    def test_slack_label_does_not_grab_unrelated_number(self):
        result = eda_log_scan.scan_lines(["WNS met, clock period 10 ns\n"])
        self.assertEqual(result["slack_min"], {"wns": None, "tns": None})

    def test_colored_ansi_log_still_detected(self):
        result = eda_log_scan.scan_lines([
            "\x1b[31mError\x1b[0m: setup violation\n",
            "\x1b[33mWarn\x1b[0ming: clock skew\n",
            "WNS \x1b[31m-0.05\x1b[0m ns\n",
            "\x1b[32mno errors found\x1b[0m\n",
        ])
        self.assertEqual(result["counts"]["error"], 1)
        self.assertEqual(result["counts"]["warning"], 1)
        self.assertEqual(result["slack_min"]["wns"], -0.05)
        self.assertNotIn("\x1b", result["hits"]["error"][0])

    def test_plural_counts_and_fractional_slack(self):
        result = eda_log_scan.scan_lines([
            "3 errors found\n",
            "2 warnings issued\n",
            "critical warnings: 1\n",
            "Error count: 0\n",
            "WNS -.5 ns  TNS -.25 ns\n",
        ])
        self.assertEqual(result["counts"]["error"], 2)
        self.assertEqual(result["counts"]["warning"], 1)
        self.assertEqual(result["slack_min"], {"wns": -0.5, "tns": -0.25})


if __name__ == "__main__":
    unittest.main()
