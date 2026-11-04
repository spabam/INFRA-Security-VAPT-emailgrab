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

import smtp_permutation_checker as smtp


class FakeSMTP:
    """Minimal smtplib.SMTP stand-in for offline verification tests."""

    def __init__(self, accept=None, catch_all=False):
        self.accept = set(accept or [])
        self.catch_all = catch_all
        self.rcpts = []

    def helo(self, name=""):
        return (250, b"ok")

    def mail(self, sender):
        return (250, b"ok")

    def rcpt(self, addr):
        self.rcpts.append(addr)
        if self.catch_all:
            return (250, b"ok")
        if addr in self.accept:
            return (250, b"ok")
        return (550, b"no such user")

    def quit(self):
        return (221, b"bye")


class GenerationTests(unittest.TestCase):
    def test_generate_includes_roles_and_permutations(self):
        candidates = smtp.generate_candidates(
            "example.com", [("Jane", "Doe")], include_roles=True)
        self.assertIn("admin@example.com", candidates)
        self.assertIn("jane.doe@example.com", candidates)
        self.assertIn("jdoe@example.com", candidates)

    def test_no_roles_flag(self):
        candidates = smtp.generate_candidates(
            "example.com", [("Jane", "Doe")], include_roles=False)
        self.assertNotIn("admin@example.com", candidates)
        self.assertIn("jane.doe@example.com", candidates)


class MxParseTests(unittest.TestCase):
    def test_parses_dig_short(self):
        out = "20 alt.mail.example.com.\n10 mail.example.com."
        self.assertEqual(smtp.parse_mx(out),
                         ["mail.example.com", "alt.mail.example.com"])

    def test_parses_host_format(self):
        out = "example.com mail is handled by 5 mx.example.com."
        self.assertEqual(smtp.parse_mx(out), ["mx.example.com"])


class VerifyTests(unittest.TestCase):
    def test_verify_keeps_only_accepted(self):
        fake = FakeSMTP(accept={"jane.doe@example.com"})
        verifier = smtp.SMTPVerifier(smtp_factory=lambda host: fake)
        outcome = verifier.verify(
            ["jane.doe@example.com", "nobody@example.com"],
            ["mail.example.com"], "example.com")
        self.assertFalse(outcome["catch_all"])
        self.assertEqual(outcome["verified"], {"jane.doe@example.com"})

    def test_catch_all_detected_and_no_false_positives(self):
        fake = FakeSMTP(catch_all=True)
        verifier = smtp.SMTPVerifier(smtp_factory=lambda host: fake)
        outcome = verifier.verify(
            ["anything@example.com"], ["mail.example.com"], "example.com")
        self.assertTrue(outcome["catch_all"])
        self.assertEqual(outcome["verified"], set())

    def test_no_mx_returns_empty(self):
        verifier = smtp.SMTPVerifier(smtp_factory=lambda host: FakeSMTP())
        outcome = verifier.verify(["a@example.com"], [], "example.com")
        self.assertEqual(outcome["verified"], set())


if __name__ == "__main__":
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
