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

"""Merge email finder output files with source attribution."""

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Set, Tuple

from emailgrab_common import csv_writer
from emailgrab_common import extract_emails as extract_text_emails


# Mirrors emailgrab_common's IDN-aware pattern: the collectors can now report
# addresses on internationalized and punycode domains, and the merge step must
# not throw them away again.
EMAIL_RE = re.compile(
    r"^[A-Za-z0-9._%+-]+@(?:[^\W_]|[.-])+"
    r"\.(?:xn--[A-Za-z0-9-]{2,}|[^\W\d_]{2,})$"
)


def is_valid_email(value: str) -> bool:
    email = value.strip().lower()
    if not EMAIL_RE.fullmatch(email):
        return False
    local, domain = email.rsplit("@", 1)
    if len(local) > 64 or len(domain) > 253:
        return False
    if ".." in email or email.startswith(".") or email.endswith("."):
        return False
    return True


def candidate_from_line(line: str) -> str:
    candidate = line.strip()
    if not candidate or candidate.startswith("#"):
        return ""

    candidate = re.sub(r"^\d+\.\s+", "", candidate)

    if "," in candidate:
        candidate = candidate.split(",", 1)[0].strip()

    candidate = candidate.strip().lower()

    # Banner/boilerplate guard. In these files a line IS the address, so the
    # guard must never fire on a line that is itself a valid one: published
    # contacts such as `copyright@github.com` are real findings.
    if "copyright" in candidate and not is_valid_email(candidate):
        return ""

    return candidate


def extract_emails(path: Path) -> Set[str]:
    emails: Set[str] = set()
    if not path.exists():
        return emails

    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            candidate = candidate_from_line(line)
            if is_valid_email(candidate):
                emails.add(candidate)

    return emails


def parse_source(value: str) -> Tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError(
            f"source must use NAME=PATH format: {value}"
        )
    name, path = value.split("=", 1)
    name = name.strip()
    if not name:
        raise argparse.ArgumentTypeError("source name cannot be empty")
    return name, Path(path)


def write_summary(path: Path, total: int, unique: int) -> None:
    path.write_text(
        f"TOTAL_EMAILS_COUNT={total}\nUNIQUE_EMAILS_COUNT={unique}\n",
        encoding="utf-8",
    )


def merge_sources(sources: Iterable[Tuple[str, Path]]) -> Tuple[Dict[str, List[str]], int]:
    source_map: Dict[str, Set[str]] = {}
    total = 0

    for source_name, source_path in sources:
        emails = extract_emails(source_path)
        total += len(emails)
        for email in emails:
            source_map.setdefault(email, set()).add(source_name)

    sorted_map = {
        email: sorted(source_names)
        for email, source_names in sorted(source_map.items())
    }
    return sorted_map, total


def cmd_count(args: argparse.Namespace) -> int:
    print(len(extract_emails(Path(args.file))))
    return 0


def cmd_merge(args: argparse.Namespace) -> int:
    source_map, total = merge_sources(args.source)
    emails = sorted(source_map)

    Path(args.output_emails).write_text(
        "".join(f"{email}\n" for email in emails),
        encoding="utf-8",
    )
    Path(args.output_sources).write_text(
        json.dumps(source_map, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    write_summary(Path(args.summary), total, len(emails))
    return 0


def cmd_export_csv(args: argparse.Namespace) -> int:
    try:
        with Path(args.sources_json).open("r", encoding="utf-8") as handle:
            source_map = json.load(handle)
    except OSError as exc:
        print(f"error: cannot read {args.sources_json}: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON in {args.sources_json}: {exc}", file=sys.stderr)
        return 2

    writer = csv_writer(sys.stdout)
    writer.writerow(["Email", "Source", "Target"])
    for email in sorted(source_map):
        writer.writerow([email, ",".join(source_map[email]), args.target])
    return 0


def cmd_render_json(args: argparse.Namespace) -> int:
    emails = sorted(extract_emails(Path(args.emails)))

    source_map: Dict[str, List[str]] = {}
    if args.sources:
        try:
            with Path(args.sources).open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if isinstance(loaded, dict):
                # Keep only entries for emails present in this report.
                present = set(emails)
                source_map = {
                    email: sorted(sources)
                    for email, sources in loaded.items()
                    if email in present
                }
        except (OSError, json.JSONDecodeError):
            source_map = {}

    report = {
        "target": args.target,
        "generated": datetime.now().isoformat(timespec="seconds"),
        "unique_emails": len(emails),
        "emails": emails,
        "sources": source_map,
    }
    Path(args.output).write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return 0


def read_email_report(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"not a regular email report: {path}")
    report = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(report, dict) or not isinstance(report.get("emails"), list):
        raise ValueError(f"invalid email report: {path}")
    if any(not isinstance(email, str) for email in report["emails"]):
        raise ValueError(f"invalid email array: {path}")
    return report


def write_staged_reports(updates: List[Tuple[Path, str]]) -> None:
    """Prepare every output before replacing any existing report."""
    staged = []
    try:
        for path, contents in updates:
            fd, name = tempfile.mkstemp(prefix=f".{path.name}.harvest.", dir=path.parent)
            temporary = Path(name)
            staged.append((temporary, path))
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                os.fchmod(handle.fileno(), path.stat().st_mode & 0o777)
                handle.write(contents)
                handle.flush()
                os.fsync(handle.fileno())
        for temporary, path in staged:
            os.replace(temporary, path)
    finally:
        for temporary, _ in staged:
            temporary.unlink(missing_ok=True)


def cmd_harvest_reports(args: argparse.Namespace) -> int:
    """Merge same-target scanner findings into both automatic output formats."""
    failed = False
    for emails_file in sorted(Path(args.directory).glob("*.emails.txt")):
        if emails_file.is_symlink() or not emails_file.is_file():
            continue
        stem = emails_file.name.removesuffix(".emails.txt")
        harvested: Dict[str, Set[str]] = {}
        try:
            for tool in ("webscan", "vulnscan"):
                for extension in ("json", "html"):
                    path = emails_file.parent / f"{stem}.{tool}.{extension}"
                    if path.is_symlink() or not path.is_file():
                        continue
                    text = path.read_text(encoding="utf-8", errors="replace")
                    if extension == "json":
                        # Decode JSON escapes before extracting IDN addresses.
                        text = json.dumps(json.loads(text), ensure_ascii=False)
                    for email in extract_text_emails(text):
                        domain = email.rsplit("@", 1)[1]
                        if domain.split(".", 1)[0] in {"example", "invalid", "localhost", "localdomain"}:
                            continue
                        if any(domain == ignored or domain.endswith("." + ignored)
                               for ignored in ("andreabodei.com", "infrascan.net", "haxor.ai")):
                            continue
                        label = "Webscan" if tool == "webscan" else "Vulnscan"
                        harvested.setdefault(email, set()).add(label)
            if not harvested:
                continue

            json_path = emails_file.with_suffix(".json")
            report = read_email_report(json_path)
            emails = sorted(extract_emails(emails_file) | set(harvested) |
                            {email for email in report["emails"] if is_valid_email(email)})
            sources = report.get("sources", {})
            if not isinstance(sources, dict) or any(
                not isinstance(values, list) or any(not isinstance(value, str) for value in values)
                for values in sources.values()
            ):
                raise ValueError(f"invalid source attribution: {json_path}")
            report["sources"] = {
                email: sorted(set(sources.get(email, [])) | harvested.get(email, set()))
                for email in emails
                if email in sources or email in harvested
            }
            report.update(emails=emails, unique_emails=len(emails))
            updates = [(emails_file, "".join(email + "\n" for email in emails)),
                       (json_path, json.dumps(report, indent=2, sort_keys=True) + "\n")]
            aggregate_path = emails_file.parent / f"{stem}.emailgrab.json"
            if aggregate_path.exists() or aggregate_path.is_symlink():
                aggregate = read_email_report(aggregate_path)
                aggregate_emails = sorted(set(aggregate["emails"]) | set(emails))
                aggregate.update(emails=aggregate_emails, unique_emails=len(aggregate_emails))
                updates.append((aggregate_path, json.dumps(aggregate, indent=2, sort_keys=True) + "\n"))
            write_staged_reports(updates)
        except (OSError, ValueError) as error:
            print(f"error: cannot harvest reports for {stem}: {error}", file=sys.stderr)
            failed = True
    return 1 if failed else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    count_parser = subparsers.add_parser("count", help="Count valid emails in a file")
    count_parser.add_argument("file")
    count_parser.set_defaults(func=cmd_count)

    merge_parser = subparsers.add_parser("merge", help="Merge source files")
    merge_parser.add_argument(
        "--source",
        action="append",
        type=parse_source,
        required=True,
        help="Source mapping in NAME=PATH format",
    )
    merge_parser.add_argument("--output-emails", required=True)
    merge_parser.add_argument("--output-sources", required=True)
    merge_parser.add_argument("--summary", required=True)
    merge_parser.set_defaults(func=cmd_merge)

    csv_parser = subparsers.add_parser("export-csv", help="Export source map as CSV")
    csv_parser.add_argument("--sources-json", required=True)
    csv_parser.add_argument("--target", required=True)
    csv_parser.set_defaults(func=cmd_export_csv)

    json_parser = subparsers.add_parser(
        "render-json", help="Render a per-target JSON report from an email list")
    json_parser.add_argument("--emails", required=True,
                             help="Email list file (one address per line)")
    json_parser.add_argument("--target", required=True)
    json_parser.add_argument("--sources",
                             help="Optional {email: [sources]} JSON to attribute")
    json_parser.add_argument("--output", required=True)
    json_parser.set_defaults(func=cmd_render_json)

    harvest_parser = subparsers.add_parser(
        "harvest-reports", help="Merge co-located Webscan/Vulnscan findings into email outputs")
    harvest_parser.add_argument("--directory", required=True)
    harvest_parser.set_defaults(func=cmd_harvest_reports)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
