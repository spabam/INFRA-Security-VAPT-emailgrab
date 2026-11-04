#!/usr/bin/env python3
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
# VANTAGE / INFRA AI OU PROJECT NOTICE
# Project-maintained VAPT integration by Andrea Bodei and INFRA AI OU for the
# VANTAGE project under the European Commission DIGITAL programme.
# AUTHORIZED USE ONLY: governments, companies, professionals, and other entities
# may use these tools only with explicit permission to perform VAPT against each
# specific target and only within the approved scope and rules of engagement.
# This repository grants no explicit or implicit authorization to test any target.
# Andrea Bodei, INFRA AI OU, the VANTAGE project, the DIGITAL programme, and the
# European Commission disclaim responsibility for unauthorized use or misuse.
# See PROJECT_NOTICE.md; applicable licenses and upstream notices remain authoritative.

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
PARSER = SCRIPTS / "subdomain_result_parser.py"
sys.path.insert(0, str(SCRIPTS))

from subdomain_result_parser import parse_domainscan_report  # noqa: E402


class SubdomainReportReuseTests(unittest.TestCase):
    def write_fixture(self, directory, name, content):
        path = Path(directory) / name
        path.write_text(content, encoding="utf-8")
        return path

    def write_json_report(
        self,
        directory,
        name="example.test.domains.json",
        domain="example.test",
        results_by_tool=None,
        unique_subdomains=None,
    ):
        if results_by_tool is None:
            results_by_tool = {}
        if unique_subdomains is None:
            unique_subdomains = []
        return self.write_fixture(
            directory,
            name,
            json.dumps(
                {
                    "domain": domain,
                    "statistics": {
                        "tools_run": len(results_by_tool),
                        "unique_subdomains": len(unique_subdomains),
                    },
                    "results_by_tool": results_by_tool,
                    "unique_subdomains": unique_subdomains,
                }
            ),
        )

    def run_cli(self, cwd, *arguments):
        return subprocess.run(
            [sys.executable, str(PARSER), *(str(item) for item in arguments)],
            cwd=cwd,
            capture_output=True,
            text=True,
        )

    def test_json_report_requires_matching_normalized_domain_and_result_keys(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            report = self.write_json_report(
                tmpdir,
                domain="Example.Test.",
                results_by_tool={
                    "subfinder": [
                        "api.example.test",
                        "example.test",
                        "noise.other.test",
                    ],
                    "amass": ["www.example.test"],
                },
                unique_subdomains=[
                    "www.example.test",
                    "mail.example.test",
                    "api.example.test",
                ],
            )

            self.assertEqual(
                parse_domainscan_report(
                    report, "https://example.test:8443/contact"
                ),
                {
                    "api.example.test",
                    "mail.example.test",
                    "www.example.test",
                },
            )

    def test_json_report_mismatch_and_arbitrary_json_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mismatched = self.write_json_report(
                tmpdir,
                name="other.test.domains.json",
                domain="other.test",
                unique_subdomains=["api.other.test"],
            )
            arbitrary = self.write_fixture(
                tmpdir,
                "emails.json",
                json.dumps(
                    {
                        "domain": "example.test",
                        "emails": ["person@api.example.test"],
                        "unique_subdomains": [],
                    }
                ),
            )

            self.assertIsNone(
                parse_domainscan_report(mismatched, "example.test")
            )
            self.assertIsNone(
                parse_domainscan_report(arbitrary, "example.test")
            )

    def test_idn_and_punycode_hosts_are_parsed(self):
        # HOST_RE used to be ASCII-only, so `[A-Za-z]{2,}` could not match the
        # punycode TLD `xn--p1ai` and no IDN host was ever extracted.
        with tempfile.TemporaryDirectory() as tmpdir:
            report = self.write_json_report(
                tmpdir,
                name="xn--e1afmkfd.xn--p1ai.domains.json",
                domain="xn--e1afmkfd.xn--p1ai",
                unique_subdomains=[
                    "api.xn--e1afmkfd.xn--p1ai",
                    "почта.пример.рф",
                ],
            )
            self.assertEqual(
                parse_domainscan_report(report, "пример.рф"),
                {
                    "api.xn--e1afmkfd.xn--p1ai",
                    "xn--80a1acny.xn--e1afmkfd.xn--p1ai",
                },
            )

    def test_empty_json_report_is_valid(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            report = self.write_json_report(tmpdir)
            self.assertEqual(
                parse_domainscan_report(report, "example.test"), set()
            )

    def test_txt_report_requires_exact_matching_header(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            report = self.write_fixture(
                tmpdir,
                "example.test.domains.txt",
                "# Subdomain Enumeration Results for example.test\n"
                "# Total unique subdomains found: 4\n\n"
                "www.example.test\n"
                "api.example.test\n"
                "example.test\n"
                "noise.other.test\n",
            )

            self.assertEqual(
                parse_domainscan_report(report, "example.test"),
                {"api.example.test", "www.example.test"},
            )

    def test_mismatched_or_inexact_txt_header_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mismatched = self.write_fixture(
                tmpdir,
                "other.test.domains.txt",
                "# Subdomain Enumeration Results for other.test\n"
                "api.other.test\n",
            )
            inexact = self.write_fixture(
                tmpdir,
                "example.test.domains.txt",
                "# Subdomain Enumeration Results for example.test \n"
                "api.example.test\n",
            )

            self.assertIsNone(
                parse_domainscan_report(mismatched, "example.test")
            )
            self.assertIsNone(
                parse_domainscan_report(inexact, "example.test")
            )

    def test_empty_txt_report_is_valid(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            report = self.write_fixture(
                tmpdir,
                "example.test.domains.txt",
                "# Subdomain Enumeration Results for example.test\n"
                "# Total unique subdomains found: 0\n",
            )
            self.assertEqual(
                parse_domainscan_report(report, "example.test"), set()
            )

    def test_arbitrary_text_and_email_lists_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            arbitrary = self.write_fixture(
                tmpdir,
                "notes.txt",
                "api.example.test\nadmin@dev.example.test\n",
            )
            self.assertIsNone(
                parse_domainscan_report(arbitrary, "example.test")
            )

    def test_validated_cli_unions_valid_reports_and_sorts_output(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            json_report = self.write_json_report(
                tmpdir,
                results_by_tool={"subfinder": ["www.example.test"]},
                unique_subdomains=["api.example.test", "www.example.test"],
            )
            txt_report = self.write_fixture(
                tmpdir,
                "example.test.domains.txt",
                "# Subdomain Enumeration Results for example.test\n"
                "mail.example.test\n"
                "api.example.test\n",
            )
            wrong_report = self.write_json_report(
                tmpdir,
                name="other.test.domains.json",
                domain="other.test",
                unique_subdomains=["dev.other.test"],
            )
            output = Path(tmpdir) / "subdomains.txt"

            result = self.run_cli(
                tmpdir,
                "example.test",
                json_report,
                txt_report,
                wrong_report,
                "--validated-reports",
                "--output",
                output,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "3")
            self.assertEqual(
                output.read_text(encoding="utf-8"),
                "api.example.test\nmail.example.test\nwww.example.test\n",
            )

    def test_validated_cli_returns_zero_for_valid_empty_report(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            report = self.write_json_report(tmpdir)
            output = Path(tmpdir) / "subdomains.txt"

            result = self.run_cli(
                tmpdir,
                "example.test",
                report,
                "--validated-reports",
                "--output",
                output,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "0")
            self.assertEqual(output.read_text(encoding="utf-8"), "")

    def test_validated_cli_returns_three_when_no_report_is_valid(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            invalid = self.write_fixture(
                tmpdir,
                "emails.txt",
                "person@example.test\n",
            )
            output = Path(tmpdir) / "subdomains.txt"

            result = self.run_cli(
                tmpdir,
                "example.test",
                invalid,
                "--validated-reports",
                "--output",
                output,
            )

            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertEqual(result.stdout.strip(), "0")
            self.assertEqual(output.read_text(encoding="utf-8"), "")

    def test_validated_cli_returns_two_for_input_or_output_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            missing = Path(tmpdir) / "missing.json"
            output = Path(tmpdir) / "subdomains.txt"
            input_error = self.run_cli(
                tmpdir,
                "example.test",
                missing,
                "--validated-reports",
                "--output",
                output,
            )

            valid = self.write_json_report(tmpdir)
            output_directory = Path(tmpdir) / "output-directory"
            output_directory.mkdir()
            output_error = self.run_cli(
                tmpdir,
                "example.test",
                valid,
                "--validated-reports",
                "--output",
                output_directory,
            )

            self.assertEqual(input_error.returncode, 2)
            self.assertIn("I/O error", input_error.stderr)
            self.assertEqual(output_error.returncode, 2)
            self.assertIn("I/O error", output_error.stderr)

    def test_legacy_cli_remains_permissive_without_validation_flag(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            raw = self.write_fixture(
                tmpdir,
                "raw.txt",
                "api.example.test\nadmin@dev.example.test\n",
            )
            output = Path(tmpdir) / "subdomains.txt"

            result = self.run_cli(
                tmpdir,
                "example.test",
                raw,
                "--output",
                output,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                output.read_text(encoding="utf-8"),
                "api.example.test\ndev.example.test\n",
            )


if __name__ == "__main__":
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
