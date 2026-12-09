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

"""Shared email extraction, validation, and normalization helpers.

Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com

Every EmailGrab collector previously carried its own copy of the email regex
and validator. Several of those copies used the character class ``[A-Z|a-z]``,
which mistakenly treats the pipe ``|`` as a literal member of the class (so a
bogus TLD such as ``a|b`` validated). This module is the single source of truth
for that logic; import it instead of re-declaring the pattern.
"""

import csv
import os
import pwd
import re
import sys
from pathlib import Path
from typing import Any, Iterable, List, Set, TextIO, Tuple


# A spreadsheet treats a cell that starts with one of these characters as a
# formula. Collected values (emails, URLs, sources) come from target-controlled
# pages and records, so a CSV report must not carry them as live formulas.
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def csv_safe_cell(value: Any) -> str:
    """Return ``value`` as text that a spreadsheet will not run as a formula."""
    text = "" if value is None else str(value)
    if text.startswith(_CSV_FORMULA_PREFIXES):
        return "'" + text
    return text


class SafeCsvWriter:
    """A ``csv.writer`` whose cells pass through :func:`csv_safe_cell`."""

    def __init__(self, handle: TextIO, **kwargs: Any) -> None:
        # Reviewed: every row goes through writerow below, which neutralises
        # formula cells; defusedcsv is not a dependency of EmailGrab.
        self._writer = csv.writer(handle, **kwargs)  # nosemgrep: python.lang.security.use-defusedcsv

    def writerow(self, row: Iterable[Any]) -> Any:
        return self._writer.writerow([csv_safe_cell(cell) for cell in row])

    def writerows(self, rows: Iterable[Iterable[Any]]) -> None:
        for row in rows:
            self.writerow(row)


def csv_writer(handle: TextIO, **kwargs: Any) -> SafeCsvWriter:
    """Return a CSV writer that neutralises formula cells (CSV injection)."""
    return SafeCsvWriter(handle, **kwargs)


def is_safe_command_operand(value: str) -> bool:
    """Return true when ``value`` can be passed to a CLI tool as an operand.

    A domain or host taken from the command line is handed to ``dig``,
    ``host`` and ``whois`` as a positional argument. A value that starts with
    ``-`` would be read as an option instead (``dig -f FILE`` reads a batch
    file), and whitespace or control characters never belong in a host name.
    """
    text = str(value or "")
    return bool(text) and not text.startswith("-") and not any(
        ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in text
    )


def require_dispatched_aiuser(label: str = "EmailGrab collector") -> bool:
    """Return true only inside the fixed-user EmailGrab scan boundary."""
    try:
        account = pwd.getpwnam("aiuser")
    except KeyError:
        print(f"{label}: required account aiuser is unavailable", file=sys.stderr)
        return False
    valid = (
        os.geteuid() == account.pw_uid
        and os.environ.get("VANTAGE_DISPATCHED") == "1"
        and os.environ.get("HOME") == account.pw_dir
        and os.environ.get("USER") == "aiuser"
        and os.environ.get("LOGNAME") == "aiuser"
    )
    if not valid:
        print(
            f"{label}: internal helper requires a dispatched aiuser emailgrab scan",
            file=sys.stderr,
        )
    return valid

# Pattern fragments shared by every expression below.
#
# The domain part is deliberately NOT ASCII-only: an ASCII class never matches
# an internationalized domain (``kontakt@münchen.de``) nor a punycode TLD
# (``xn--p1ai``), so every address on such a domain used to be reported as
# "no emails found" rather than as an unsupported domain. Local-parts stay
# ASCII; SMTPUTF8 local-parts are rare enough that widening them costs more in
# false positives than it buys.
_LOCAL = r"[A-Za-z0-9._%+-]+"
_TLD = r"(?:xn--[A-Za-z0-9-]{2,}|[^\W\d_]{2,})"
_DOMAIN = r"(?:[^\W_]|[.-])+\." + _TLD

# Extraction pattern: word-boundary anchored, IDN-aware TLD class.
EMAIL_REGEX = re.compile(
    r"\b" + _LOCAL + r"@" + _DOMAIN + r"\b",
    re.IGNORECASE,
)

# Fully anchored pattern for validating a single already-isolated candidate.
EMAIL_FULLMATCH = re.compile(_LOCAL + r"@" + _DOMAIN)

# A punycode label is the ASCII encoding of an IDN label; it carries digits and
# hyphens, so ``str.isalpha()`` rejects it and it needs its own test.
PUNYCODE_LABEL = re.compile(r"xn--[A-Za-z0-9-]{2,}", re.IGNORECASE)

# ``@`` appears in plenty of strings that are not addresses. These two forms
# are near-universal on modern sites and used to be reported as findings:
# retina asset filenames (``logo@2x.png``) and SSH clone URLs
# (``git@github.com``).
NON_EMAIL_TLDS = frozenset({
    "png", "jpg", "jpeg", "gif", "svg", "svgz", "webp", "avif", "ico", "bmp",
    "tif", "tiff", "css", "js", "mjs", "cjs", "map", "json", "xml", "woff",
    "woff2", "ttf", "eot", "otf", "mp3", "mp4", "webm", "ogg", "pdf",
})

# Hosts whose ``git@`` user is an SSH transport account, never a mailbox.
GIT_CLONE_HOSTS = frozenset({
    "github.com", "gitlab.com", "bitbucket.org", "codeberg.org",
    "gitea.com", "git.sr.ht", "ssh.dev.azure.com", "vs-ssh.visualstudio.com",
})

# Retina/density suffix of an asset filename: ``@2x``, ``@3x``, ``@1.5x``.
RETINA_SUFFIX = re.compile(r"\d+(?:\.\d+)?x")

# Common obfuscation forms seen in "anti-scraping" markup, plus mailto/quoted
# JavaScript string variants that hide otherwise plain addresses.
OBFUSCATED_PATTERNS = [
    re.compile(
        _LOCAL + r"\s*\[at\]\s*(?:[^\W_]|[.-])+\s*\[dot\]\s*" + _TLD,
        re.IGNORECASE,
    ),
    re.compile(
        _LOCAL + r"\s*\(at\)\s*(?:[^\W_]|[.-])+\s*\(dot\)\s*" + _TLD,
        re.IGNORECASE,
    ),
    re.compile(
        _LOCAL + r"\s+at\s+(?:[^\W_]|[.-])+\s+dot\s+" + _TLD,
        re.IGNORECASE,
    ),
    re.compile(
        r"mailto:\s*(" + _LOCAL + r"@" + _DOMAIN + r")",
        re.IGNORECASE,
    ),
    re.compile(
        r"[\"'](" + _LOCAL + r"@" + _DOMAIN + r")[\"']",
        re.IGNORECASE,
    ),
]

# Role/functional local-parts commonly present on a domain. Used both for
# scraping heuristics and for candidate generation.
COMMON_LOCAL_PARTS = [
    "admin", "info", "contact", "support", "sales", "marketing", "help",
    "service", "webmaster", "postmaster", "hostmaster", "abuse", "security",
    "noreply", "no-reply", "root", "hello", "office", "hr", "careers",
    "press", "media", "billing", "accounts", "legal", "privacy",
]

# Name-permutation templates. ``{f}`` first initial, ``{l}`` last initial,
# ``{first}`` / ``{last}`` full name parts.
PERMUTATION_TEMPLATES = [
    "{first}", "{last}", "{first}.{last}", "{first}_{last}", "{first}{last}",
    "{f}{last}", "{f}.{last}", "{first}{l}", "{f}{l}", "{last}.{first}",
    "{last}{first}",
]


def clean_email(email: str) -> str:
    """Normalize a raw candidate: de-obfuscate, strip wrappers, lowercase."""
    email = email.replace("[at]", "@").replace("[dot]", ".")
    email = email.replace("(at)", "@").replace("(dot)", ".")
    email = re.sub(r"\s+at\s+", "@", email, flags=re.IGNORECASE)
    email = re.sub(r"\s+dot\s+", ".", email, flags=re.IGNORECASE)
    if email.lower().startswith("mailto:"):
        email = email[7:]
    email = re.sub(r"[\"'<>]", "", email)
    email = email.replace(" ", "")
    return email.strip().lower()


def is_valid_email(email: str) -> bool:
    """Structurally validate an email address (RFC-pragmatic, not exhaustive)."""
    if not email:
        return False
    email = email.strip().lower()
    if len(email) > 254 or email.count("@") != 1:
        return False
    if ".." in email or email.startswith(".") or email.endswith("."):
        return False
    if not EMAIL_FULLMATCH.fullmatch(email):
        return False

    local, domain = email.split("@", 1)
    if not local or len(local) > 64:
        return False
    if not domain or len(domain) > 253 or "." not in domain:
        return False
    if local.startswith(".") or local.endswith("."):
        return False

    tld = domain.rsplit(".", 1)[-1]
    if len(tld) < 2:
        return False
    if not tld.isalpha() and not PUNYCODE_LABEL.fullmatch(tld):
        return False

    # Structurally valid, but never a mailbox.
    if tld in NON_EMAIL_TLDS:
        return False
    if RETINA_SUFFIX.fullmatch(domain.split(".", 1)[0]):
        return False
    if local == "git" and domain in GIT_CLONE_HOSTS:
        return False
    return True


def extract_emails(text: str, include_obfuscated: bool = True) -> Set[str]:
    """Return the set of valid, normalized emails found anywhere in ``text``."""
    found: Set[str] = set()
    if not text:
        return found

    for match in EMAIL_REGEX.findall(text):
        candidate = clean_email(match)
        if is_valid_email(candidate):
            found.add(candidate)

    if include_obfuscated:
        for pattern in OBFUSCATED_PATTERNS:
            for match in pattern.findall(text):
                if isinstance(match, tuple):
                    match = match[0]
                candidate = clean_email(match)
                if is_valid_email(candidate):
                    found.add(candidate)

    return found


def normalize_domain(domain: str) -> str:
    """Lowercase a domain and fold IDN/punycode spellings onto one form.

    ``münchen.de`` and ``xn--mnchen-3ya.de`` are the same domain, so both must
    compare equal; a target typed either way has to match addresses written
    the other way. Domains the IDNA codec rejects are returned as-is.
    """
    domain = (domain or "").lower().strip().lstrip("@").strip(".")
    if not domain:
        return ""
    try:
        return domain.encode("idna").decode("ascii")
    except UnicodeError:
        return domain


def matches_domain(email: str, domain: str, include_subdomains: bool = True) -> bool:
    """True when ``email`` belongs to ``domain`` (or a subdomain of it)."""
    if "@" not in email:
        return False
    email_domain = normalize_domain(email.rsplit("@", 1)[1])
    domain = normalize_domain(domain)
    if email_domain == domain:
        return True
    if include_subdomains and email_domain.endswith("." + domain):
        return True
    return False


def role_addresses(domain: str) -> List[str]:
    """Generate role/functional addresses for ``domain``."""
    domain = domain.lower().strip().lstrip("@")
    return [f"{local}@{domain}" for local in COMMON_LOCAL_PARTS]


def permutations_for_name(first: str, last: str, domain: str) -> Set[str]:
    """Generate first/last name-permutation addresses for ``domain``."""
    first = re.sub(r"[^a-z]", "", (first or "").lower())
    last = re.sub(r"[^a-z]", "", (last or "").lower())
    domain = domain.lower().strip().lstrip("@")
    if not domain:
        return set()

    values = {"first": first, "last": last,
              "f": first[:1], "l": last[:1]}
    results: Set[str] = set()
    for template in PERMUTATION_TEMPLATES:
        try:
            local = template.format(**values)
        except (KeyError, IndexError):
            continue
        # Skip templates that collapse to empty/partial when a name half is
        # missing (e.g. "{first}.{last}" with no last name -> "john.").
        if not local or local.startswith(".") or local.endswith("."):
            continue
        if "{" in local or ".." in local:
            continue
        candidate = f"{local}@{domain}"
        if is_valid_email(candidate):
            results.add(candidate)
    return results


def dedupe_sorted(emails: Iterable[str]) -> List[str]:
    """Lowercase, validate, deduplicate, and sort a collection of emails."""
    unique = {clean_email(e) for e in emails}
    return sorted(e for e in unique if is_valid_email(e))


def report_outputs(output: str) -> List[Tuple[str, str]]:
    """Return the (path, format) pairs to write for a requested --output path.

    Every collector emits BOTH a plain ``.txt`` and a structured ``.json``
    report by default, derived from the requested path's stem. If the requested
    path already carries another savable extension (e.g. ``.csv``), that format
    is written too. Order is stable: txt, json, then any extra.
    """
    path = Path(output)
    ext = path.suffix.lower().lstrip(".")
    stem = str(path.with_suffix(""))
    formats = {"txt": f"{stem}.txt", "json": f"{stem}.json"}
    if ext == "csv":
        formats["csv"] = f"{stem}.csv"
    ordered = ["txt", "json", "csv"]
    return [(formats[fmt], fmt) for fmt in ordered if fmt in formats]
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
