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

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import emailgrab_common as common


class CommonEmailTests(unittest.TestCase):
    def test_valid_and_invalid_addresses(self):
        self.assertTrue(common.is_valid_email("jane.doe@example.com"))
        self.assertTrue(common.is_valid_email("a+b@sub.example.co.uk"))
        self.assertFalse(common.is_valid_email("no-at-symbol.com"))
        self.assertFalse(common.is_valid_email("two@@example.com"))
        self.assertFalse(common.is_valid_email("dot@example."))
        self.assertFalse(common.is_valid_email("double..dot@example.com"))

    def test_pipe_class_bug_is_fixed(self):
        # The old '[A-Z|a-z]' class treated '|' as a literal TLD char.
        self.assertFalse(common.is_valid_email("user@example.a|b"))
        self.assertEqual(common.extract_emails("reach user@example.a|b now"), set())

    def test_tld_must_be_alphabetic(self):
        self.assertFalse(common.is_valid_email("user@example.c0m"))
        self.assertFalse(common.is_valid_email("user@example.123"))

    def test_idn_domains_are_matched(self):
        # An ASCII-only domain class matched no IDN address at all, so every
        # such target reported "no emails found" instead of a finding.
        self.assertTrue(common.is_valid_email("kontakt@münchen.de"))
        self.assertIn(
            "kontakt@münchen.de",
            common.extract_emails("Schreiben Sie an kontakt@münchen.de bitte."),
        )
        self.assertIn(
            "info@пример.рф",
            common.extract_emails("Contact: info@пример.рф"),
        )

    def test_punycode_tlds_are_matched(self):
        # `xn--p1ai` carries digits and hyphens, so `[A-Za-z]{2,}` never matched
        # it and `str.isalpha()` rejected it.
        self.assertTrue(common.is_valid_email("info@example.xn--p1ai"))
        self.assertIn(
            "info@example.xn--p1ai",
            common.extract_emails("write to info@example.xn--p1ai"),
        )

    def test_idn_and_punycode_spellings_are_the_same_domain(self):
        self.assertTrue(common.matches_domain("kontakt@münchen.de", "münchen.de"))
        self.assertTrue(
            common.matches_domain("kontakt@münchen.de", "xn--mnchen-3ya.de"))
        self.assertTrue(
            common.matches_domain("kontakt@xn--mnchen-3ya.de", "münchen.de"))
        self.assertFalse(common.matches_domain("kontakt@münster.de", "münchen.de"))

    def test_retina_asset_filenames_are_not_addresses(self):
        # `logo@2x.png` / `logo@3x.png` are on nearly every modern site.
        for asset in ("logo@2x.png", "logo@3x.png", "icon@1.5x.webp",
                      "sprite@2x.svg", "bundle@2x.css"):
            self.assertFalse(common.is_valid_email(asset), asset)
        self.assertEqual(
            common.extract_emails('<img srcset="/img/logo@2x.png 2x">'),
            set(),
        )

    def test_asset_extensions_are_never_tlds(self):
        for asset in ("hero@banner.jpg", "map@source.js", "font@bold.woff2"):
            self.assertFalse(common.is_valid_email(asset), asset)

    def test_git_clone_urls_are_not_addresses(self):
        self.assertFalse(common.is_valid_email("git@github.com"))
        self.assertFalse(common.is_valid_email("git@gitlab.com"))
        self.assertEqual(
            common.extract_emails("git clone git@github.com:acme/tool.git"),
            set(),
        )
        # Only the `git` SSH user is excluded, not the whole host.
        self.assertTrue(common.is_valid_email("copyright@github.com"))

    def test_extract_plain_and_obfuscated(self):
        text = (
            "Plain: root@example.test. "
            "Obfuscated: info [at] example [dot] org, "
            "sales (at) example (dot) net, "
            "mailto:contact@example.io and \"api@example.dev\""
        )
        found = common.extract_emails(text)
        self.assertIn("root@example.test", found)
        self.assertIn("info@example.org", found)
        self.assertIn("sales@example.net", found)
        self.assertIn("contact@example.io", found)
        self.assertIn("api@example.dev", found)

    def test_matches_domain_includes_subdomains(self):
        self.assertTrue(common.matches_domain("a@example.com", "example.com"))
        self.assertTrue(common.matches_domain("a@mail.example.com", "example.com"))
        self.assertFalse(
            common.matches_domain("a@mail.example.com", "example.com",
                                  include_subdomains=False)
        )
        self.assertFalse(common.matches_domain("a@notexample.com", "example.com"))

    def test_role_addresses(self):
        addrs = common.role_addresses("example.com")
        self.assertIn("admin@example.com", addrs)
        self.assertIn("abuse@example.com", addrs)
        self.assertTrue(all(common.is_valid_email(a) for a in addrs))

    def test_permutations_for_name(self):
        perms = common.permutations_for_name("Jane", "Doe", "example.com")
        self.assertIn("jane.doe@example.com", perms)
        self.assertIn("jdoe@example.com", perms)
        self.assertIn("jane@example.com", perms)
        self.assertTrue(all(common.is_valid_email(p) for p in perms))
        # Missing last name should not yield trailing-dot locals.
        partial = common.permutations_for_name("Jane", "", "example.com")
        self.assertNotIn("jane.@example.com", partial)
        self.assertIn("jane@example.com", partial)

    def test_dedupe_sorted(self):
        result = common.dedupe_sorted(
            ["B@Example.com", "b@example.com", "a@example.com", "bad-email"]
        )
        self.assertEqual(result, ["a@example.com", "b@example.com"])

    def test_report_outputs_always_txt_and_json(self):
        self.assertEqual(
            common.report_outputs("out.txt"),
            [("out.txt", "txt"), ("out.json", "json")],
        )
        self.assertEqual(
            common.report_outputs("out.json"),
            [("out.txt", "txt"), ("out.json", "json")],
        )
        # A .csv request keeps csv as well, but txt+json are still guaranteed.
        self.assertEqual(
            common.report_outputs("dir/report.csv"),
            [("dir/report.txt", "txt"), ("dir/report.json", "json"),
             ("dir/report.csv", "csv")],
        )
        # No extension still yields both.
        self.assertEqual(
            common.report_outputs("report"),
            [("report.txt", "txt"), ("report.json", "json")],
        )

    def test_csv_writer_neutralises_formula_cells(self):
        import io
        buffer = io.StringIO()
        writer = common.csv_writer(buffer)
        writer.writerow(["=HYPERLINK(1)@x.test", "+1@x.test", "jane@x.test", 3])
        self.assertEqual(
            buffer.getvalue().splitlines(),
            ["'=HYPERLINK(1)@x.test,'+1@x.test,jane@x.test,3"],
        )

    def test_command_operand_rejects_option_like_values(self):
        self.assertTrue(common.is_safe_command_operand("example.com"))
        self.assertFalse(common.is_safe_command_operand("-f/etc/passwd"))
        self.assertFalse(common.is_safe_command_operand("a b.test"))
        self.assertFalse(common.is_safe_command_operand(""))


if __name__ == "__main__":
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
