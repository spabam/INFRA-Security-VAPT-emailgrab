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

from search_email_checker import SUPPORTED_ENGINES, SearchEmailChecker, SEARCH_DORKS


class CapturingResponse:
    status_code = 200

    def __init__(self, query):
        # Echo a query-specific address so unioning across dorks is observable.
        slug = "".join(c for c in query if c.isalnum())[:12] or "q"
        self.text = f"<div class='result'>{slug}@example.test</div>"
        self.content = self.text.encode("utf-8")

    def raise_for_status(self):
        return None


class CapturingSession:
    def __init__(self):
        self.queries = []
        self.headers = {}

    def get(self, url, params=None, timeout=None, verify=True):
        query = ""
        if params:
            query = params.get("q") or params.get("p") or ""
        self.queries.append(query)
        return CapturingResponse(query)


class SearchDorkTests(unittest.TestCase):
    def test_every_dork_runs_against_each_engine(self):
        checker = SearchEmailChecker(delay=0, timeout=1)
        session = CapturingSession()
        checker.session = session

        checker.search_domain("example.test", engines=["duckduckgo", "yahoo"])

        # One request per (engine, dork).
        self.assertEqual(len(session.queries), 2 * len(SEARCH_DORKS))
        # Dorks are expanded with the target domain.
        self.assertTrue(any("@example.test" in q for q in session.queries))
        self.assertTrue(any(q.startswith("site:example.test") for q in session.queries))

    def test_results_union_across_dorks(self):
        checker = SearchEmailChecker(delay=0, timeout=1)
        checker.session = CapturingSession()

        result = checker.search_domain("example.test", engines=["duckduckgo"])

        # Each distinct dork yields a distinct address, so more than one email
        # is collected (the old single-query path could only ever return one).
        self.assertGreater(len(result["emails"]), 1)

    def test_advertised_engines_are_all_implemented(self):
        """The advertised set must equal the set that actually runs.

        Bing was advertised as a default while the CLI whitelist dropped it,
        so a quarter of the promised coverage silently never ran.
        """
        checker = SearchEmailChecker(delay=0, timeout=1)
        self.assertEqual(set(SUPPORTED_ENGINES), set(checker.search_engines))
        self.assertEqual(set(SUPPORTED_ENGINES), set(checker.query_param))


if __name__ == "__main__":
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
