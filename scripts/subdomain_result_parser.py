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

"""Extract target-domain subdomains from domainscan/subdomain output."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable, Optional, Set
from urllib.parse import urlparse


# Labels may be internationalized (any-script letters) and the TLD may be
# either alphabetic (``.de``) or punycode (``xn--p1ai``); an ASCII-only class
# matches neither, which silently dropped every IDN host.
HOST_RE = re.compile(
    r"\b(?:[^\W_](?:(?:[^\W_]|-){0,61}[^\W_])?\.)+"
    r"(?:xn--[A-Za-z0-9-]{2,}|[^\W\d_]{2,})\b"
)


def normalize_domain(value: str) -> str:
    value = value.strip().lower()
    if "://" in value:
        parsed = urlparse(value)
        value = parsed.netloc or parsed.path
    value = value.split("/", 1)[0].split(":", 1)[0].strip(".")
    if not value:
        return value
    # Fold IDN and punycode spellings onto one form so a unicode host still
    # matches a punycode target domain (and the other way round).
    try:
        return value.encode("idna").decode("ascii")
    except UnicodeError:
        return value


def is_valid_subdomain(host: str, domain: str) -> bool:
    host = normalize_domain(host)
    if host == domain or not host.endswith(f".{domain}"):
        return False
    labels = host.split(".")
    return all(label and len(label) <= 63 for label in labels)


def add_candidate(host: str, domain: str, subdomains: Set[str]) -> None:
    host = normalize_domain(host)
    if is_valid_subdomain(host, domain):
        subdomains.add(host)


def walk_json(value) -> Iterable[str]:
    if isinstance(value, dict):
        for child in value.values():
            yield from walk_json(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_json(child)
    elif isinstance(value, str):
        yield value


def parse_file(path: Path, domain: str) -> Set[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    subdomains: Set[str] = set()

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None

    if data is not None:
        for candidate in walk_json(data):
            add_candidate(candidate, domain, subdomains)

    for match in HOST_RE.findall(text):
        add_candidate(match, domain, subdomains)

    return subdomains


def parse_domainscan_report(path: Path, domain: str) -> Optional[Set[str]]:
    """Parse a validated, same-target domainscan JSON or TXT report.

    ``None`` means that the file is not an identifiable domainscan report for
    the requested domain.  An empty set is a valid report with no discovered
    subdomains.  File access errors intentionally propagate so CLI callers can
    distinguish an input error from an invalid report.
    """

    normalized_domain = normalize_domain(domain)
    if not normalized_domain:
        return None

    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None

    if data is not None:
        if not isinstance(data, dict):
            return None
        report_domain = data.get("domain")
        results_by_tool = data.get("results_by_tool")
        unique_subdomains = data.get("unique_subdomains")
        if (
            not isinstance(report_domain, str)
            or normalize_domain(report_domain) != normalized_domain
            or not isinstance(results_by_tool, dict)
            or not isinstance(unique_subdomains, list)
        ):
            return None

        subdomains: Set[str] = set()
        for result_value in (results_by_tool, unique_subdomains):
            for candidate in walk_json(result_value):
                add_candidate(candidate, normalized_domain, subdomains)
        return subdomains

    lines = text.splitlines()
    expected_header = (
        f"# Subdomain Enumeration Results for {normalized_domain}"
    )
    if not lines or lines[0] != expected_header:
        return None

    subdomains = set()
    for line in lines[1:]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        for candidate in HOST_RE.findall(stripped):
            add_candidate(candidate, normalized_domain, subdomains)
    return subdomains


def _write_subdomains(path: Path, subdomains: Set[str]) -> None:
    path.write_text(
        "".join(f"{subdomain}\n" for subdomain in sorted(subdomains)),
        encoding="utf-8",
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain", help="Parent target domain")
    parser.add_argument("files", nargs="+", help="domainscan/subdomain output files")
    parser.add_argument("--output", "-o", required=True, help="Parsed subdomain output path")
    parser.add_argument(
        "--validated-reports",
        action="store_true",
        help="accept only identifiable same-target domainscan JSON/TXT reports",
    )
    args = parser.parse_args(argv)

    domain = normalize_domain(args.domain)
    subdomains: Set[str] = set()
    if args.validated_reports:
        valid_report_found = False
        try:
            for file_name in args.files:
                parsed = parse_domainscan_report(Path(file_name), domain)
                if parsed is None:
                    continue
                valid_report_found = True
                subdomains.update(parsed)
            _write_subdomains(Path(args.output), subdomains)
        except OSError as exc:
            print(f"subdomain report I/O error: {exc}", file=sys.stderr)
            return 2

        print(len(subdomains))
        return 0 if valid_report_found else 3

    for file_name in args.files:
        path = Path(file_name)
        if path.exists():
            subdomains.update(parse_file(path, domain))

    _write_subdomains(Path(args.output), subdomains)
    print(len(subdomains))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
