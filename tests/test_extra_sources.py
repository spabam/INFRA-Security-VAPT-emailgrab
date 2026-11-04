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
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import extra_sources as ex


class FakeResponse:
    def __init__(self, payload, status=200, text=""):
        self._payload = payload
        self.status_code = status
        self.text = text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class RecordingSession:
    def __init__(self, responses):
        self.headers = {}
        self._responses = responses  # dict: url-substring -> FakeResponse
        self.requested = []

    def get(self, url, params=None, timeout=None, verify=True):
        self.requested.append(url)
        for key, response in self._responses.items():
            if key in url:
                return response
        return FakeResponse(None, status=404)


class CrtShTests(unittest.TestCase):
    def test_extracts_on_domain_emails_and_ignores_others(self):
        data = [
            {"common_name": "mail.example.com",
             "name_value": "security@example.com\nadmin@sub.example.com"},
            {"common_name": "x", "name_value": "stranger@other.com"},
        ]
        found = ex.emails_from_crtsh_json(data, "example.com")
        self.assertEqual(found, {"security@example.com", "admin@sub.example.com"})

    def test_non_list_is_safe(self):
        self.assertEqual(ex.emails_from_crtsh_json({"x": 1}, "example.com"), set())


class SecurityTxtTests(unittest.TestCase):
    def test_parses_contact_mailto(self):
        body = (
            "# security policy\n"
            "Contact: mailto:security@example.com\n"
            "Contact: https://example.com/report\n"
            "Encryption: https://example.com/pgp.txt\n"
        )
        self.assertEqual(
            ex.emails_from_security_txt(body, "example.com"),
            {"security@example.com"},
        )


class SoaTests(unittest.TestCase):
    def test_decodes_rname_to_email(self):
        soa = "ns1.example.com. hostmaster.example.com. 2024010101 7200 3600 12096 3600"
        self.assertEqual(parse := ex.parse_soa_rname(soa, "example.com"),
                         {"hostmaster@example.com"})

    def test_unescapes_dotted_local_part(self):
        soa = "ns.example.com. john\\.doe.example.com. 1 2 3 4 5"
        self.assertIn("john.doe@example.com", ex.parse_soa_rname(soa, "example.com"))


class RdapTests(unittest.TestCase):
    def test_extracts_vcard_and_plain_emails(self):
        data = {
            "entities": [
                {"vcardArray": ["vcard", [
                    ["version", {}, "text", "4.0"],
                    ["email", {}, "text", "abuse@example.com"],
                ]]},
                {"email": "registrar@example.net"},
            ]
        }
        found = ex.emails_from_rdap_json(data, "example.com")
        self.assertIn("abuse@example.com", found)
        self.assertIn("registrar@example.net", found)


class HunterTests(unittest.TestCase):
    def test_extracts_email_values(self):
        data = {"data": {"emails": [
            {"value": "jane@example.com"},
            {"value": "not-an-email"},
        ]}}
        self.assertEqual(ex.emails_from_hunter_json(data, "example.com"),
                         {"jane@example.com"})


class CollectorTests(unittest.TestCase):
    def test_crtsh_collector_records_source(self):
        session = RecordingSession({
            "crt.sh": FakeResponse([
                {"common_name": "x", "name_value": "ir@example.com"}
            ]),
        })
        finder = ex.ExtraSources("example.com", session=session)
        finder.collect_crtsh()
        self.assertIn("ir@example.com", finder.emails)
        self.assertIn("ir@example.com", finder.source_map["crtsh"])

    def test_soa_collector_uses_injected_runner(self):
        finder = ex.ExtraSources("example.com")
        finder.collect_soa(runner=lambda d: "n. hostmaster.example.com. 1 2 3 4 5")
        self.assertIn("hostmaster@example.com", finder.emails)

    def test_run_dispatches_selected_sources_only(self):
        session = RecordingSession({
            "crt.sh": FakeResponse([{"name_value": "a@example.com"}]),
        })
        finder = ex.ExtraSources("example.com", session=session)
        finder.run(["crtsh"])
        self.assertEqual(finder.emails, {"a@example.com"})
        # security.txt / rdap endpoints were never requested.
        self.assertTrue(all("crt.sh" in u for u in session.requested))


class DualOutputTests(unittest.TestCase):
    def test_cli_writes_both_txt_and_json(self):
        import json as _json
        import tempfile
        from pathlib import Path as _Path

        with tempfile.TemporaryDirectory() as tmp:
            base = _Path(tmp) / "report.txt"
            # Exercise the importable CLI implementation with its collector
            # mocked. The executable helper itself is intentionally guarded by
            # the managed aiuser boundary.
            argv = ["extra_sources.py", "example.invalid", "--sources", "soa",
                    "--output", str(base)]
            with mock.patch.object(sys, "argv", argv), \
                    mock.patch.object(ex.ExtraSources, "run", return_value=set()):
                self.assertEqual(ex.main(), 0)
            txt = _Path(tmp) / "report.txt"
            js = _Path(tmp) / "report.json"
            self.assertTrue(txt.exists(), "plain .txt report missing")
            self.assertTrue(js.exists(), "structured .json report missing")
            # JSON is well-formed.
            _json.loads(js.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
