#!/usr/bin/env python3
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
"""Verify that report harvesting preserves complete TXT/JSON email results."""

import json
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class EmailGrabHarvestTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="emailgrab-harvest.")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.txt = self.directory / "website.test.emails.txt"
        self.report = self.directory / "website.test.emails.json"
        self.original = ["contact@website.test", "kontakt@münchen.de",
                         "team@xn--e1afmkfd.xn--p1ai"]
        self.txt.write_text("\n".join(self.original) + "\n", encoding="utf-8")
        self.report.write_text(json.dumps({
            "target": "website.test", "generated": "2026-01-01T00:00:00",
            "emails": self.original, "unique_emails": len(self.original),
            "sources": {email: ["Web"] for email in self.original},
        }) + "\n", encoding="utf-8")

    def harvest(self):
        source = (ROOT / "scripts/emailgrab.wrapper").read_text(encoding="utf-8")
        start = source.index("# --- Harvest e-mail addresses")
        end = source.index('\nif has_help_arg "$@"; then', start)
        script = ("set -euo pipefail\n" + source[start:end] +
                  f"\nSCANNER_DIR={shlex.quote(str(ROOT))}\n" +
                  f"harvest_scanner_reports {shlex.quote(str(self.directory))}\n")
        return subprocess.run(["bash", "-c", script], capture_output=True,
                              text=True, timeout=10)

    def test_no_reports_preserves_unicode_and_punycode_emails_without_rewriting(self):
        original_txt, original_json = self.txt.read_bytes(), self.report.read_bytes()
        result = self.harvest()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.txt.read_bytes(), original_txt)
        self.assertEqual(self.report.read_bytes(), original_json)

    def test_harvesting_updates_both_formats_counts_and_source_attribution(self):
        (self.directory / "website.test.webscan.json").write_text(json.dumps({
            "contact": "new@website.test", "international": "help@münchen.de",
            "existing": "contact@website.test",
        }), encoding="utf-8")
        (self.directory / "website.test.vulnscan.html").write_text(
            "<html>new@website.test other@website.test logo@2x.png "
            "git@github.com info@andreabodei.com fake@example.com</html>\n",
            encoding="utf-8",
        )
        aggregate = self.directory / "website.test.emailgrab.json"
        aggregate.write_text(json.dumps({"emails": self.original,
                                         "unique_emails": len(self.original)}))
        result = self.harvest()
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = sorted(self.original + ["new@website.test", "other@website.test",
                                            "help@münchen.de"])
        self.assertEqual(self.txt.read_text().splitlines(), expected)
        report = json.loads(self.report.read_text())
        self.assertEqual(report["emails"], expected)
        self.assertEqual(report["unique_emails"], len(expected))
        self.assertEqual(report["sources"]["new@website.test"], ["Vulnscan", "Webscan"])
        self.assertEqual(report["sources"]["contact@website.test"], ["Web", "Webscan"])
        self.assertEqual(report["target"], "website.test")
        self.assertEqual(json.loads(aggregate.read_text())["emails"], expected)
        self.assertEqual(json.loads(aggregate.read_text())["unique_emails"], len(expected))

    def test_invalid_json_does_not_modify_the_existing_email_list(self):
        self.report.write_text("invalid JSON\n")
        (self.directory / "website.test.webscan.html").write_text("new@website.test\n")
        before = self.txt.read_bytes()
        result = self.harvest()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.txt.read_bytes(), before)
        self.assertEqual(self.report.read_text(), "invalid JSON\n")

    def test_unrelated_and_symlinked_scanner_reports_are_not_harvested(self):
        other = self.directory / "other.test.webscan.html"
        other.write_text("unrelated@other.test\n")
        (self.directory / "website.test.webscan.html").symlink_to(other)
        before = self.txt.read_bytes(), self.report.read_bytes()
        result = self.harvest()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.txt.read_bytes(), self.report.read_bytes()), before)


if __name__ == "__main__":
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
