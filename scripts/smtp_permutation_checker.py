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

"""Generate candidate addresses and optionally verify them over SMTP.

Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com

Turns known employee names into likely addresses (first.last@, flast@, ...)
plus role addresses, then — only when explicitly asked with --verify — probes
the domain's MX with SMTP ``RCPT TO`` to keep the ones the server accepts.

SAFETY:
  * Candidate GENERATION is the default and touches nothing on the network.
  * VERIFICATION is intrusive (it opens SMTP sessions to a third party's mail
    server) and is therefore opt-in via --verify. Catch-all servers accept
    every recipient, so verification detects that first and refuses to claim
    false positives. Only use verification where you are authorized to.
"""

import argparse
import json
import smtplib
import subprocess  # nosec B404 -- subprocess runs fixed argument lists without a shell; see the calls below
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set

import emailgrab_common as common


def load_names(name_file: Optional[str], inline: Optional[str]) -> List[tuple]:
    """Return a list of (first, last) tuples from a file and/or inline string.

    Each name line is "First Last" (extra tokens beyond the last become the
    surname's leading part is ignored; only first and last token are used).
    """
    raw: List[str] = []
    if name_file:
        raw.extend(Path(name_file).read_text(encoding="utf-8").splitlines())
    if inline:
        raw.extend(inline.split(","))

    names: List[tuple] = []
    for line in raw:
        parts = line.strip().split()
        if not parts:
            continue
        first = parts[0]
        last = parts[-1] if len(parts) > 1 else ""
        names.append((first, last))
    return names


def generate_candidates(domain: str, names: List[tuple],
                        include_roles: bool = True) -> Set[str]:
    """Build the candidate address set (pure, no network)."""
    candidates: Set[str] = set()
    if include_roles:
        candidates.update(common.role_addresses(domain))
    for first, last in names:
        candidates.update(common.permutations_for_name(first, last, domain))
    return {c for c in candidates if common.is_valid_email(c)}


def parse_mx(dig_output: str) -> List[str]:
    """Parse MX hostnames (sorted by preference) from dig/host output."""
    hosts: List[tuple] = []
    for line in (dig_output or "").splitlines():
        tokens = line.split()
        if not tokens:
            continue
        # `dig +short MX` -> "10 mail.example.com."
        if len(tokens) == 2 and tokens[0].isdigit():
            hosts.append((int(tokens[0]), tokens[1].rstrip(".")))
            continue
        # `host -t MX` -> "example.com mail is handled by 10 mail.example.com."
        if "handled by" in line:
            try:
                pref = int(tokens[-2])
                hosts.append((pref, tokens[-1].rstrip(".")))
            except (ValueError, IndexError):
                continue
    hosts.sort(key=lambda item: item[0])
    return [host for _, host in hosts]


def resolve_mx(domain: str, timeout: int = 10) -> List[str]:
    """Resolve MX hosts via dig/host (returns [] on failure)."""
    if not common.is_safe_command_operand(domain):
        return []
    for cmd in (["dig", "+short", "MX", domain],
                ["host", "-t", "MX", domain]):
        try:
            # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit, python.lang.security.audit.dangerous-subprocess-use-tainted-env-args -- argv list without a shell; the domain passed is_safe_command_operand, so it cannot become an option
            result = subprocess.run(cmd, capture_output=True, text=True,  # nosec B603 -- argv list, no shell; the domain passed is_safe_command_operand above
                                    timeout=timeout)
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode == 0 and result.stdout.strip():
            hosts = parse_mx(result.stdout)
            if hosts:
                return hosts
    return []


class SMTPVerifier:
    """Verify recipients against an MX host using RCPT TO.

    ``smtp_factory`` builds an object compatible with ``smtplib.SMTP`` (helo,
    mail, rcpt, quit) so the verification logic can be unit-tested offline.
    """

    def __init__(self, mail_from: str = "verify@example.com",
                 timeout: int = 10, verbose: bool = False,
                 smtp_factory: Optional[Callable] = None):
        self.mail_from = mail_from
        self.timeout = timeout
        self.verbose = verbose
        self.smtp_factory = smtp_factory or self._default_factory

    def _default_factory(self, host: str):
        return smtplib.SMTP(host, 25, timeout=self.timeout)

    def _log(self, message: str) -> None:
        if self.verbose:
            print(message)

    def is_catch_all(self, server, domain: str) -> bool:
        """A server that accepts a random nonexistent local-part is catch-all."""
        probe = f"zzq-nonexistent-emailgrab-probe@{domain}"
        try:
            code, _ = server.rcpt(probe)
        except smtplib.SMTPException:
            return False
        return 250 <= code < 260

    def verify(self, candidates: List[str], mx_hosts: List[str],
               domain: str) -> Dict[str, object]:
        """Return {'catch_all': bool, 'verified': set, 'checked': int}."""
        result = {"catch_all": False, "verified": set(), "checked": 0}
        if not mx_hosts:
            self._log("No MX hosts; cannot verify")
            return result

        host = mx_hosts[0]
        try:
            server = self.smtp_factory(host)
        except (OSError, smtplib.SMTPException) as exc:
            self._log(f"SMTP connect to {host} failed: {exc}")
            return result

        try:
            try:
                server.helo("emailgrab.local")
                server.mail(self.mail_from)
            except smtplib.SMTPException as exc:
                self._log(f"SMTP handshake failed: {exc}")
                return result

            if self.is_catch_all(server, domain):
                self._log("MX is catch-all; skipping per-address verification")
                result["catch_all"] = True
                return result

            for candidate in candidates:
                try:
                    code, _ = server.rcpt(candidate)
                except smtplib.SMTPException:
                    continue
                finally:
                    result["checked"] += 1
                if 250 <= code < 260:
                    result["verified"].add(candidate)
                    self._log(f"  verified: {candidate}")
        finally:
            try:
                server.quit()
            except smtplib.SMTPException:
                pass
        return result


def save_results(path: str, domain: str, emails: List[str]) -> None:
    output = Path(path)
    if output.suffix.lower() == ".json":
        output.write_text(json.dumps(
            {"domain": domain, "emails": sorted(emails)}, indent=2) + "\n",
            encoding="utf-8")
    else:
        with output.open("w", encoding="utf-8") as handle:
            handle.write(f"# SMTP Permutation Results for {domain}\n")
            handle.write(f"# Total: {len(emails)}\n\n")
            for email in sorted(emails):
                handle.write(f"{email}\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate (and optionally SMTP-verify) candidate addresses")
    parser.add_argument("domain", nargs="?", help="Target domain")
    parser.add_argument("--names", help="File of 'First Last' names, one per line")
    parser.add_argument("--names-inline", help="Comma-separated 'First Last' names")
    parser.add_argument("--no-roles", action="store_true",
                        help="Do not include role addresses (admin@, info@, ...)")
    parser.add_argument("--verify", action="store_true",
                        help="INTRUSIVE: probe the MX with SMTP RCPT TO. "
                             "Only use where authorized.")
    parser.add_argument("--mail-from", default="verify@example.com")
    parser.add_argument("--output", "-o", help="Output file (.txt/.json)")
    parser.add_argument("--timeout", "-t", type=int, default=10)
    parser.add_argument("--verbose", "-v", action="store_true")

    if len(sys.argv) == 1:
        parser.print_help()
        return 0

    args = parser.parse_args()
    if not args.domain:
        parser.error("domain is required")

    names = load_names(args.names, args.names_inline)
    candidates = generate_candidates(args.domain, names,
                                     include_roles=not args.no_roles)
    ordered = sorted(candidates)
    print(f"Generated {len(ordered)} candidate addresses for {args.domain}")

    emails = ordered
    if args.verify:
        mx_hosts = resolve_mx(args.domain, timeout=args.timeout)
        verifier = SMTPVerifier(mail_from=args.mail_from, timeout=args.timeout,
                                verbose=args.verbose)
        outcome = verifier.verify(ordered, mx_hosts, args.domain)
        if outcome["catch_all"]:
            print("MX is catch-all; verification unreliable, keeping generated "
                  "candidates unverified.")
        else:
            emails = sorted(outcome["verified"])
            print(f"SMTP-verified {len(emails)} of {outcome['checked']} probed")

    for email in emails:
        print(email)

    if args.output:
        # Always emit both a plain .txt and a structured .json report.
        for out_path, _ in common.report_outputs(args.output):
            save_results(out_path, args.domain, emails)
            print(f"Results saved to: {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main() if common.require_dispatched_aiuser("smtp_permutation_checker.py") else 77)
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
