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

"""Find target-domain email addresses in public GitHub code search results."""

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Set
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

import emailgrab_common as common

# Retained for callers/tests that import the module-level pattern.
EMAIL_RE = common.EMAIL_REGEX


class GitHubEmailChecker:
    def __init__(
        self,
        domain: str,
        output_file: Optional[str] = None,
        format_type: str = "txt",
        token: Optional[str] = None,
        timeout: int = 15,
        max_results: int = 50,
        verbose: bool = False,
    ):
        self.domain = domain.lower().strip()
        self.output_file = output_file
        self.format_type = format_type
        self.token = token or os.environ.get("GITHUB_TOKEN")
        self.timeout = timeout
        self.max_results = max_results
        self.verbose = verbose
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "EmailGrab-GitHub-Email-Checker/1.0",
                "Accept": "application/vnd.github+json",
            }
        )
        if self.token:
            self.session.headers["Authorization"] = f"Bearer {self.token}"

        self.emails: Set[str] = set()
        self.email_sources: Dict[str, Set[str]] = {}
        self.stats = {
            "start_time": None,
            "end_time": None,
            "emails_found": 0,
            "api_results_scanned": 0,
            "web_results_scanned": 0,
            "errors": 0,
            "used_api": bool(self.token),
        }

    def is_target_email(self, email: str) -> bool:
        email = email.lower().strip()
        return (common.is_valid_email(email)
                and common.matches_domain(email, self.domain,
                                          include_subdomains=True))

    def add_email(self, email: str, source: str) -> None:
        email = common.clean_email(email)
        if not self.is_target_email(email):
            return
        self.emails.add(email)
        self.email_sources.setdefault(email, set()).add(source)
        if self.verbose:
            print(f"Found {email} in {source}")

    def extract_emails(self, text: str, source: str) -> None:
        for email in common.extract_emails(text or ""):
            self.add_email(email, source)

    def _respect_rate_limit(self, response: requests.Response) -> None:
        """Back off when GitHub signals the rate limit is exhausted.

        The code/commit search endpoints expose a low per-minute budget and a
        separate secondary limit. Honour ``Retry-After`` when present, otherwise
        pause when the primary quota is spent and its reset time is known.
        """
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                delay = min(60.0, float(retry_after))
            except ValueError:
                delay = 5.0
            if self.verbose:
                print(f"Rate limited; sleeping {delay:.0f}s (Retry-After)")
            time.sleep(max(0.0, delay))
            return

        remaining = response.headers.get("X-RateLimit-Remaining")
        reset = response.headers.get("X-RateLimit-Reset")
        if remaining == "0" and reset:
            try:
                # Reset is an absolute epoch; sleeping the whole window is too
                # long for a scan, so cap the pause.
                delay = min(30.0, max(0.0, float(reset) - time.time()))
            except ValueError:
                delay = 5.0
            if self.verbose:
                print(f"Primary rate limit exhausted; sleeping {delay:.0f}s")
            time.sleep(delay)

    def search_api_code(self) -> None:
        if not self.token:
            return

        remaining = self.max_results
        page = 1
        query = f'"{self.domain}" in:file'

        while remaining > 0:
            per_page = min(remaining, 100)
            try:
                response = self.session.get(
                    "https://api.github.com/search/code",
                    params={"q": query, "per_page": per_page, "page": page},
                    timeout=self.timeout,
                )
                if response.status_code in (401, 403):
                    self._respect_rate_limit(response)
                    self.stats["errors"] += 1
                    if self.verbose:
                        print(f"GitHub API search unavailable: HTTP {response.status_code}")
                    return
                response.raise_for_status()
                self._respect_rate_limit(response)
                data = response.json()
            except requests.RequestException as exc:
                self.stats["errors"] += 1
                if self.verbose:
                    print(f"GitHub API search failed: {exc}")
                return

            items = data.get("items", [])
            if not items:
                return

            for item in items:
                source = item.get("html_url") or item.get("url") or "github-api"
                self.stats["api_results_scanned"] += 1
                content_url = item.get("url")
                if not content_url:
                    continue
                try:
                    raw_response = self.session.get(
                        content_url,
                        headers={
                            **self.session.headers,
                            "Accept": "application/vnd.github.raw",
                        },
                        timeout=self.timeout,
                    )
                    raw_response.raise_for_status()
                    self.extract_emails(raw_response.text, source)
                    self._respect_rate_limit(raw_response)
                except requests.RequestException:
                    self.stats["errors"] += 1

            remaining -= len(items)
            if len(items) < per_page:
                return
            page += 1

    def search_api_commits(self) -> None:
        """Search commit metadata, where author/committer emails leak directly.

        Commit search returns the author and committer email in the JSON, so no
        per-item raw fetch is needed. This is typically the richest GitHub
        source for real, personal-but-work-linked addresses.
        """
        if not self.token:
            return

        remaining = self.max_results
        page = 1
        query = f'"{self.domain}"'

        while remaining > 0:
            per_page = min(remaining, 100)
            try:
                response = self.session.get(
                    "https://api.github.com/search/commits",
                    params={"q": query, "per_page": per_page, "page": page},
                    headers={
                        **self.session.headers,
                        # GA endpoint; the cloak-preview media type stays valid.
                        "Accept": "application/vnd.github.cloak-preview+json",
                    },
                    timeout=self.timeout,
                )
                if response.status_code in (401, 403, 422):
                    self._respect_rate_limit(response)
                    self.stats["errors"] += 1
                    if self.verbose:
                        print(f"GitHub commit search unavailable: HTTP {response.status_code}")
                    return
                response.raise_for_status()
                self._respect_rate_limit(response)
                data = response.json()
            except requests.RequestException as exc:
                self.stats["errors"] += 1
                if self.verbose:
                    print(f"GitHub commit search failed: {exc}")
                return

            items = data.get("items", [])
            if not items:
                return

            for item in items:
                source = item.get("html_url") or "github-commit"
                self.stats["api_results_scanned"] += 1
                commit = item.get("commit") or {}
                for role in ("author", "committer"):
                    person = commit.get(role) or {}
                    email = person.get("email")
                    if email:
                        self.add_email(email, source)
                # The commit message itself can carry contact addresses.
                self.extract_emails(commit.get("message", ""), source)

            remaining -= len(items)
            if len(items) < per_page:
                return
            page += 1

    def search_web_code(self) -> None:
        query = quote_plus(f'"{self.domain}"')
        url = f"https://github.com/search?q={query}&type=code"

        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException as exc:
            self.stats["errors"] += 1
            if self.verbose:
                print(f"GitHub web search failed: {exc}")
            return

        self.stats["web_results_scanned"] += 1
        soup = BeautifulSoup(response.text, "html.parser")
        self.extract_emails(soup.get_text("\n"), url)

    def run(self) -> bool:
        self.stats["start_time"] = datetime.now()
        if self.verbose:
            print(f"Searching GitHub for target-domain emails: {self.domain}")

        self.search_api_code()
        self.search_api_commits()
        if len(self.emails) < self.max_results:
            self.search_web_code()

        self.stats["end_time"] = datetime.now()
        self.stats["emails_found"] = len(self.emails)

        if self.output_file:
            self.save_results()

        self.print_summary()
        return True

    def save_results(self) -> None:
        # Always emit both a plain .txt and a structured .json report (plus .csv
        # when the requested path used that extension).
        for path, fmt in common.report_outputs(self.output_file):
            self._write_report(Path(path), fmt)

    def _write_report(self, output_path: "Path", format_type: str) -> None:
        if format_type == "json":
            stats = dict(self.stats)
            for key in ("start_time", "end_time"):
                if stats.get(key) is not None:
                    stats[key] = stats[key].isoformat()
            data = {
                "domain": self.domain,
                "timestamp": datetime.now().isoformat(),
                "stats": stats,
                "emails": sorted(self.emails),
                "sources": {
                    email: sorted(sources)
                    for email, sources in sorted(self.email_sources.items())
                },
            }
            output_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            return

        if format_type == "csv":
            with output_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["Email", "Domain", "Source"])
                for email in sorted(self.emails):
                    writer.writerow(
                        [email, self.domain, ";".join(sorted(self.email_sources[email]))]
                    )
            return

        with output_path.open("w", encoding="utf-8") as handle:
            handle.write(f"# GitHub Email Checker Results for {self.domain}\n")
            handle.write(f"# Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            handle.write(f"# Total emails found: {len(self.emails)}\n\n")
            for email in sorted(self.emails):
                handle.write(f"{email}\n")

    def print_summary(self) -> None:
        print("GitHub Email Checker Summary")
        print("=" * 60)
        print(f"Target Domain: {self.domain}")
        print(f"Emails Found: {len(self.emails)}")
        print(f"API Results Scanned: {self.stats['api_results_scanned']}")
        print(f"Web Results Scanned: {self.stats['web_results_scanned']}")
        print(f"Errors: {self.stats['errors']}")
        if self.emails:
            print("\nEmail Addresses Found:")
            for email in sorted(self.emails):
                print(email)
        else:
            print("\nNo target-domain emails found in GitHub search results")


def print_banner() -> None:
    print(
        """
GitHub Email Checker
====================

Searches public GitHub code search results for email addresses belonging to
the target domain. Uses GITHUB_TOKEN for GitHub API code search when present
and falls back to public GitHub web search otherwise.
"""
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Find target-domain email addresses in public GitHub code search results."
    )
    parser.add_argument("domain", nargs="?", help="Target domain to search for")
    parser.add_argument("--output", "-o", help="Output file path")
    parser.add_argument(
        "--format",
        choices=["txt", "csv", "json"],
        default="txt",
        help="Output format (default: txt)",
    )
    parser.add_argument("--token", help="GitHub token (default: GITHUB_TOKEN)")
    parser.add_argument("--timeout", type=int, default=15, help="Request timeout")
    parser.add_argument(
        "--max-results",
        type=int,
        default=50,
        help="Maximum GitHub code results to scan when API search is available",
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    parser.add_argument("--banner", action="store_true", help="Show banner and exit")

    if len(sys.argv) == 1:
        return 0

    args = parser.parse_args()
    if args.banner:
        print_banner()
        return 0
    if not args.domain:
        parser.error("domain is required unless using --banner")

    checker = GitHubEmailChecker(
        domain=args.domain,
        output_file=args.output,
        format_type=args.format,
        token=args.token,
        timeout=args.timeout,
        max_results=args.max_results,
        verbose=args.verbose,
    )
    return 0 if checker.run() else 1


if __name__ == "__main__":
    raise SystemExit(main() if common.require_dispatched_aiuser("github_email_checker.py") else 77)
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
