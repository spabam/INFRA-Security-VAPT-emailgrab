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

"""Passive email sources: certificate transparency, security.txt, SOA, RDAP.

Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com

These are cheap, key-free OSINT sources that the other collectors miss:

* crt.sh   - certificate transparency logs (rfc822 SANs and subdomains)
* security.txt - the standardized /.well-known/security.txt contact address
* SOA RNAME    - the zone-administrator mailbox encoded in the DNS SOA record
* RDAP     - structured registration data (often less redacted than WHOIS)
* Hunter.io    - optional, only when HUNTER_API_KEY is set

The network layer is intentionally thin and every response parser is a pure
function so the behavior can be unit-tested without touching the network.
"""

import argparse
import json
import os
import subprocess  # nosec B404 -- subprocess runs fixed argument lists without a shell; see the calls below
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set
from urllib.parse import quote, quote_plus

import requests

import emailgrab_common as common


DEFAULT_SOURCES = ["crtsh", "securitytxt", "soa", "rdap", "hunter"]

REDACTED = "***REDACTED***"


def redact_secret(value, secret: Optional[str]) -> str:
    """Stringify ``value`` with every occurrence of ``secret`` masked.

    Exception text from HTTP clients routinely embeds the request URL, and a
    URL-encoded credential still leaks, so both spellings are replaced.
    """
    text = str(value)
    if not secret:
        return text
    for form in (secret, quote(secret, safe=""), quote_plus(secret)):
        if form:
            text = text.replace(form, REDACTED)
    return text


# --------------------------------------------------------------------------
# Pure parsers (unit-testable, no network)
# --------------------------------------------------------------------------
def emails_from_crtsh_json(data, domain: str) -> Set[str]:
    """Extract on-domain emails from a crt.sh JSON array."""
    emails: Set[str] = set()
    if not isinstance(data, list):
        return emails
    for entry in data:
        if not isinstance(entry, dict):
            continue
        blob = "\n".join(
            str(entry.get(field, ""))
            for field in ("common_name", "name_value", "issuer_name")
        )
        for email in common.extract_emails(blob):
            if common.matches_domain(email, domain, include_subdomains=True):
                emails.add(email)
    return emails


def emails_from_security_txt(text: str, domain: str) -> Set[str]:
    """Extract Contact emails from a security.txt body."""
    emails: Set[str] = set()
    for line in (text or "").splitlines():
        line = line.strip()
        if line.startswith("#") or not line:
            continue
        # Contact: mailto:security@example.com  (or a bare address)
        for email in common.extract_emails(line):
            emails.add(email)
    return emails


def parse_soa_rname(soa_text: str, domain: str) -> Set[str]:
    """Decode the administrator mailbox from an SOA record's RNAME field.

    In DNS the RNAME encodes the first label as the local-part, so
    ``hostmaster.example.com.`` means ``hostmaster@example.com``. A literal
    ``\\.`` escape in the local-part is unescaped to a real dot.
    """
    emails: Set[str] = set()
    tokens = (soa_text or "").split()
    # SOA layout is: MNAME RNAME SERIAL REFRESH RETRY EXPIRE MINIMUM. The RNAME
    # (admin mailbox) is the token immediately preceding the first numeric
    # token, which works for both `dig +short` and `host -t SOA` output.
    serial_index = next(
        (i for i, tok in enumerate(tokens) if tok.isdigit()), None
    )
    if serial_index is None or serial_index == 0:
        return emails
    rname = tokens[serial_index - 1].rstrip(".")
    if not rname or "." not in rname:
        return emails

    # Split on the first unescaped dot to separate local-part from domain.
    local = ""
    rest = rname
    i = 0
    while i < len(rname):
        if rname[i] == "\\" and i + 1 < len(rname):
            local += rname[i + 1]
            i += 2
            continue
        if rname[i] == ".":
            rest = rname[i + 1:]
            break
        local += rname[i]
        i += 1
    candidate = f"{local}@{rest}"
    if common.is_valid_email(candidate):
        emails.add(candidate.lower())
    return emails


def _walk_rdap_emails(node, out: Set[str]) -> None:
    """Recursively collect email strings from an RDAP JSON structure."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "email" and isinstance(value, str):
                for email in common.extract_emails(value):
                    out.add(email)
            else:
                _walk_rdap_emails(value, out)
    elif isinstance(node, list):
        # vCard arrays encode emails as ["email", {...}, "text", "a@b.com"].
        for i, item in enumerate(node):
            if (item == "email" and i + 3 < len(node) + 1
                    and isinstance(node[-1], str)):
                for email in common.extract_emails(node[-1]):
                    out.add(email)
            _walk_rdap_emails(item, out)


def emails_from_rdap_json(data, domain: str) -> Set[str]:
    """Extract all emails present anywhere in an RDAP domain response."""
    emails: Set[str] = set()
    _walk_rdap_emails(data, emails)
    return emails


def emails_from_hunter_json(data, domain: str) -> Set[str]:
    """Extract emails from a Hunter.io domain-search response."""
    emails: Set[str] = set()
    if not isinstance(data, dict):
        return emails
    payload = data.get("data") or {}
    for record in payload.get("emails", []) or []:
        value = record.get("value") if isinstance(record, dict) else None
        if value and common.is_valid_email(value):
            emails.add(value.lower())
    return emails


# --------------------------------------------------------------------------
# Network collectors
# --------------------------------------------------------------------------
class ExtraSources:
    def __init__(self, domain: str, timeout: int = 15, verbose: bool = False,
                 insecure: bool = False, session: Optional[requests.Session] = None):
        self.domain = domain.lower().strip().lstrip("@")
        self.timeout = timeout
        self.verbose = verbose
        self.verify_tls = not insecure
        self.session = session or requests.Session()
        self.session.headers.setdefault(
            "User-Agent", "EmailGrab-ExtraSources/1.0")
        self.emails: Set[str] = set()
        self.source_map: Dict[str, Set[str]] = {}
        self.errors = 0

    def _log(self, message: str) -> None:
        if self.verbose:
            print(message)

    def _record(self, emails: Set[str], source: str) -> None:
        for email in emails:
            self.emails.add(email)
            self.source_map.setdefault(source, set()).add(email)

    def collect_crtsh(self) -> None:
        url = f"https://crt.sh/?q=%25.{self.domain}&output=json"
        try:
            response = self.session.get(url, timeout=self.timeout,
                                        verify=self.verify_tls)
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            self.errors += 1
            self._log(f"crt.sh failed: {exc}")
            return
        self._record(emails_from_crtsh_json(data, self.domain), "crtsh")

    def collect_security_txt(self) -> None:
        for path in ("/.well-known/security.txt", "/security.txt"):
            url = f"https://{self.domain}{path}"
            try:
                response = self.session.get(url, timeout=self.timeout,
                                            verify=self.verify_tls)
                if response.status_code != 200:
                    continue
                self._record(
                    emails_from_security_txt(response.text, self.domain),
                    "securitytxt",
                )
            except requests.RequestException as exc:
                self._log(f"security.txt {path} failed: {exc}")

    def collect_soa(self, runner=None) -> None:
        """Query the SOA record and decode its administrator mailbox."""
        runner = runner or self._run_dig
        soa_text = runner(self.domain)
        if soa_text is None:
            self.errors += 1
            return
        self._record(parse_soa_rname(soa_text, self.domain), "soa")

    def _run_dig(self, domain: str) -> Optional[str]:
        if not common.is_safe_command_operand(domain):
            return None
        for cmd in (["dig", "+short", "SOA", domain],
                    ["host", "-t", "SOA", domain]):
            try:
                # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit -- argv list without a shell; the domain passed is_safe_command_operand, so it cannot become an option
                result = subprocess.run(cmd, capture_output=True, text=True,  # nosec B603 -- argv list, no shell; the domain passed is_safe_command_operand above
                                        timeout=self.timeout)
            except (OSError, subprocess.SubprocessError):
                continue
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout
        return None

    def collect_rdap(self) -> None:
        url = f"https://rdap.org/domain/{self.domain}"
        try:
            response = self.session.get(url, timeout=self.timeout,
                                        verify=self.verify_tls)
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            self.errors += 1
            self._log(f"RDAP failed: {exc}")
            return
        self._record(emails_from_rdap_json(data, self.domain), "rdap")

    def collect_hunter(self) -> None:
        api_key = os.environ.get("HUNTER_API_KEY")
        if not api_key:
            self._log("Hunter.io skipped (HUNTER_API_KEY not set)")
            return
        url = "https://api.hunter.io/v2/domain-search"
        try:
            # The key travels in a header, never in the query string: requests
            # builds HTTPError as "... for url: {response.url}", so a key sent
            # as a parameter would be echoed verbatim by the handler below on
            # every 401/429 -- into the console, CI logs and any tee'd file.
            response = self.session.get(
                url,
                params={"domain": self.domain},
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=self.timeout, verify=self.verify_tls,
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            self.errors += 1
            # Defence in depth: redact anyway, in case a redirect or a proxy
            # puts the key back into the message.
            self._log(f"Hunter.io failed: {redact_secret(exc, api_key)}")
            return
        self._record(emails_from_hunter_json(data, self.domain), "hunter")

    def run(self, sources: List[str]) -> Set[str]:
        dispatch = {
            "crtsh": self.collect_crtsh,
            "securitytxt": self.collect_security_txt,
            "soa": self.collect_soa,
            "rdap": self.collect_rdap,
            "hunter": self.collect_hunter,
        }
        for name in sources:
            handler = dispatch.get(name)
            if not handler:
                self._log(f"Unknown source: {name}")
                continue
            self._log(f"Collecting from {name}...")
            handler()
        return self.emails


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------
def save_results(path: str, domain: str, emails: Set[str],
                 source_map: Dict[str, Set[str]]) -> None:
    output = Path(path)
    suffix = output.suffix.lower()
    ordered = sorted(emails)
    if suffix == ".json":
        output.write_text(
            json.dumps(
                {
                    "domain": domain,
                    "timestamp": datetime.now().isoformat(),
                    "emails": ordered,
                    "sources": {k: sorted(v) for k, v in source_map.items()},
                },
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )
    elif suffix == ".csv":
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = common.csv_writer(handle)
            writer.writerow(["Email", "Domain", "Source"])
            reverse: Dict[str, List[str]] = {}
            for source, addrs in source_map.items():
                for addr in addrs:
                    reverse.setdefault(addr, []).append(source)
            for email in ordered:
                writer.writerow([email, domain, ";".join(sorted(reverse.get(email, [])))])
    else:
        with output.open("w", encoding="utf-8") as handle:
            handle.write(f"# Extra Sources Results for {domain}\n")
            handle.write(f"# Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            handle.write(f"# Total emails found: {len(ordered)}\n\n")
            for email in ordered:
                handle.write(f"{email}\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Passive email sources (crt.sh, security.txt, SOA, RDAP, Hunter)")
    parser.add_argument("domain", nargs="?", help="Target domain")
    parser.add_argument("--output", "-o", help="Output file (.txt/.json/.csv)")
    parser.add_argument("--sources", default=",".join(DEFAULT_SOURCES),
                        help="Comma-separated sources (default: all key-free + hunter)")
    parser.add_argument("--timeout", "-t", type=int, default=15)
    parser.add_argument("--insecure", action="store_true",
                        help="Disable TLS certificate verification")
    parser.add_argument("--verbose", "-v", action="store_true")

    if len(sys.argv) == 1:
        parser.print_help()
        return 0

    args = parser.parse_args()
    if not args.domain:
        parser.error("domain is required")

    sources = [s.strip() for s in args.sources.split(",") if s.strip()]
    finder = ExtraSources(args.domain, timeout=args.timeout,
                          verbose=args.verbose, insecure=args.insecure)
    emails = finder.run(sources)

    print(f"Extra sources found {len(emails)} emails for {args.domain}")
    for email in sorted(emails):
        print(email)

    if args.output:
        # Always emit both a plain .txt and a structured .json report.
        for out_path, _ in common.report_outputs(args.output):
            save_results(out_path, finder.domain, emails, finder.source_map)
            print(f"Results saved to: {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main() if common.require_dispatched_aiuser("extra_sources.py") else 77)
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
