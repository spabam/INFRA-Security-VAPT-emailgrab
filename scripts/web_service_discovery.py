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

"""Discover crawlable HTTP services from SA-SCAN and Nmap reports.

The module deliberately separates port-report parsing from active HTTP probing:

* ``parse`` selects one valid report for the requested target and writes one
  candidate TCP port per TSV line as ``port<TAB>services<TAB>tunnels``.
* ``probe`` tries both HTTPS and HTTP on every candidate port and writes each
  responsive endpoint URL on its own line.

An empty candidate list is a valid result when a matching report contains no
open TCP ports.  Invalid reports and reports for another target are represented
by ``None`` in the importable parsing API and by exit status 3 in the CLI.
"""

from __future__ import print_function

import argparse
import concurrent.futures
import html.parser
import http.client
import ipaddress
import json
import os
import shlex
import ssl
import sys
import tempfile
from collections import namedtuple
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

import defusedxml.ElementTree as SafeET

import emailgrab_common as common


EXIT_OK = 0
EXIT_ERROR = 2
EXIT_NO_MATCH = 3
DEFAULT_TIMEOUT = 4.0
DEFAULT_MAX_WORKERS = 16
USER_AGENT = "EmailGrab-Web-Service-Discovery/1.0"
TCP_SCAN_TYPES = {"TCP", "SYN"}
SA_TCP_INF_SCANNER_MODES = {"socket", "nmap_backend", "combined"}


# services and tunnels are sorted tuples so instances are deterministic and
# safe to compare in tests or reuse by callers.
PortCandidate = namedtuple("PortCandidate", "port services tunnels")
SelectedReport = namedtuple("SelectedReport", "path report_format candidates")


def normalize_target(value: str) -> str:
    """Return a canonical hostname from a URL, hostname, or IP address.

    Schemes, credentials, paths, query strings, fragments, brackets, and ports
    are removed.  DNS names are lower-cased and IDNA encoded; IP literals are
    returned in compressed form.  ``ValueError`` is raised for invalid input.
    """

    if value is None:
        raise ValueError("target is required")

    text = str(value).strip()
    if not text or "\x00" in text:
        raise ValueError("target is empty or invalid")

    # A bare IPv6 literal must be recognized before urlsplit sees its colons as
    # a hostname/port separator.  IPv4 is handled here as well.
    bare_ip = text
    if bare_ip.startswith("[") and bare_ip.endswith("]"):
        bare_ip = bare_ip[1:-1]
    try:
        return _canonical_ip(bare_ip)
    except ValueError:
        pass

    try:
        parsed = urlsplit(text if "://" in text else "//" + text)
        host = parsed.hostname
    except ValueError as exc:
        raise ValueError("invalid target: {}".format(value)) from exc

    if not host:
        raise ValueError("target has no hostname: {}".format(value))

    host = host.strip().rstrip(".")
    if not host:
        raise ValueError("target has no hostname: {}".format(value))

    # urllib retains the RFC 6874 percent escape in scoped IPv6 hostnames.
    ip_host = host.replace("%25", "%")
    try:
        return _canonical_ip(ip_host)
    except ValueError:
        pass

    if any(char.isspace() for char in host) or any(char in host for char in "/[]"):
        raise ValueError("invalid hostname: {}".format(host))
    if ":" in host:
        raise ValueError("invalid unbracketed IPv6 hostname: {}".format(host))

    try:
        canonical = host.encode("idna").decode("ascii").lower()
    except (UnicodeError, UnicodeDecodeError) as exc:
        raise ValueError("invalid hostname: {}".format(host)) from exc

    if not canonical or len(canonical) > 253:
        raise ValueError("invalid hostname: {}".format(host))
    return canonical


def _canonical_ip(value: str) -> str:
    """Canonicalize an IP literal while retaining an optional IPv6 scope."""

    scope = ""
    address = value
    if "%" in value:
        address, scope = value.split("%", 1)
        if not scope or any(char.isspace() for char in scope):
            raise ValueError("invalid IPv6 scope")
    parsed = ipaddress.ip_address(address)
    canonical = parsed.compressed.lower()
    if scope:
        if parsed.version != 6:
            raise ValueError("scopes are valid only for IPv6")
        canonical += "%" + scope
    return canonical


def _targets_equal(left: str, right: str) -> bool:
    try:
        return normalize_target(left) == normalize_target(right)
    except (TypeError, ValueError):
        return False


def _clean_hint(value) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.replace("\t", " ").split()).strip().lower()


def _add_candidate(
    candidates: Dict[int, Dict[str, set]],
    port,
    service="",
    tunnel="",
) -> None:
    try:
        number = int(port)
    except (TypeError, ValueError):
        return
    if not 1 <= number <= 65535:
        return

    hints = candidates.setdefault(number, {"services": set(), "tunnels": set()})
    service_hint = _clean_hint(service)
    tunnel_hint = _clean_hint(tunnel)
    if service_hint:
        hints["services"].add(service_hint)
    if tunnel_hint:
        hints["tunnels"].add(tunnel_hint)


def _finalize_candidates(
    candidates: Dict[int, Dict[str, set]]
) -> List[PortCandidate]:
    return [
        PortCandidate(
            port,
            tuple(sorted(candidates[port]["services"])),
            tuple(sorted(candidates[port]["tunnels"])),
        )
        for port in sorted(candidates)
    ]


def parse_sa_scan_json(
    path: str, expected_target: str
) -> Optional[List[PortCandidate]]:
    """Parse one matching SA-SCAN JSON report.

    ``None`` means invalid or target mismatch; an empty list is a valid report
    with no open TCP ports.
    """

    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        return None

    if not isinstance(data, dict):
        return None
    meta = data.get("meta")
    hosts = data.get("hosts")
    if not isinstance(meta, dict) or not isinstance(hosts, list):
        return None
    report_target = meta.get("target")
    if not isinstance(report_target, str) or not _targets_equal(
        report_target, expected_target
    ):
        return None

    # SA-TCPUDP-PUB records a process exit code.  A failed scan must not become
    # a reusable cache merely because it happened to leave parseable JSON.
    if "exit_code" in meta:
        try:
            if float(meta["exit_code"]) != 0:
                return None
        except (TypeError, ValueError):
            return None

    scan_type = str(meta.get("scan_type", "")).strip().upper()
    scanner_mode = str(meta.get("scanner", "")).strip().lower()
    if scan_type and scan_type not in TCP_SCAN_TYPES:
        return None
    if scanner_mode == "os_detection":
        return None

    reported_protocols = set()
    for host in hosts:
        if not isinstance(host, dict):
            continue
        ports = host.get("ports", [])
        if not isinstance(ports, list):
            continue
        for item in ports:
            if not isinstance(item, dict):
                continue
            protocol = str(item.get("protocol", "")).strip().lower()
            if protocol:
                reported_protocols.add(protocol)
    if reported_protocols and "tcp" not in reported_protocols:
        return None

    # An explicit TCP/SYN scan type preserves valid empty PUB reports, while a
    # recognized SA-TCP-INF mode preserves its valid empty socket/Nmap reports.
    # Otherwise at least one reported TCP port (of any state) is required so
    # UDP-only and ambiguous empty JSON cannot suppress a fresh port scan.
    has_tcp_scan_evidence = scan_type in TCP_SCAN_TYPES
    if scanner_mode in SA_TCP_INF_SCANNER_MODES:
        has_tcp_scan_evidence = True
    if not has_tcp_scan_evidence:
        has_tcp_scan_evidence = "tcp" in reported_protocols
    if not has_tcp_scan_evidence:
        return None

    candidates = {}  # type: Dict[int, Dict[str, set]]
    for host in hosts:
        if not isinstance(host, dict):
            continue
        ports = host.get("ports", [])
        if not isinstance(ports, list):
            continue
        for item in ports:
            if not isinstance(item, dict):
                continue
            if str(item.get("protocol", "")).lower() != "tcp":
                continue
            if str(item.get("state", "")).lower() != "open":
                continue
            service = item.get("service")
            if not isinstance(service, dict):
                service = {}
            _add_candidate(
                candidates,
                item.get("port"),
                service.get("name", ""),
                service.get("tunnel", ""),
            )
    return _finalize_candidates(candidates)


# HTML void elements never nest, so they must not move any depth counter.
# ``<br>`` and ``<img …>`` fire handle_starttag but never handle_endtag, which
# left ``_cell_depth`` permanently raised and made the parser drop every table
# cell (and therefore every row) that contained a line break or an icon.
VOID_ELEMENTS = frozenset({
    "area", "base", "basefont", "br", "col", "embed", "frame", "hr", "img",
    "input", "isindex", "keygen", "link", "meta", "param", "source", "track",
    "wbr",
})


class _StyledReportHTMLParser(html.parser.HTMLParser):
    """Extract the target and port table from SA-SCAN's styled HTML."""

    def __init__(self) -> None:
        html.parser.HTMLParser.__init__(self, convert_charrefs=True)
        self.target = ""
        self.rows = []  # type: List[List[str]]
        self.saw_port_table = False
        self.saw_empty_marker = False
        self.all_text = []  # type: List[str]
        self.metadata = {}  # type: Dict[str, str]

        self._strong_depth = 0
        self._strong_text = []  # type: List[str]
        self._awaiting_target_code = False
        self._code_depth = 0
        self._target_text = []  # type: List[str]

        self._port_table_depth = 0
        self._row = None  # type: Optional[List[str]]
        self._cell_depth = 0
        self._cell_text = []  # type: List[str]
        self._meta_item_depth = 0
        self._meta_item_text = []  # type: List[str]

    @staticmethod
    def _classes(attrs) -> set:
        value = ""
        for key, candidate in attrs:
            if key.lower() == "class":
                value = candidate or ""
                break
        return set(value.split())

    def handle_starttag(self, tag, attrs) -> None:
        tag = tag.lower()
        classes = self._classes(attrs)

        if "no-hosts" in classes or "no-ports" in classes:
            self.saw_empty_marker = True

        # A void element opens nothing, so it must leave depth accounting
        # untouched; its class attribute above is still honoured.
        if tag in VOID_ELEMENTS:
            return

        if self._meta_item_depth:
            self._meta_item_depth += 1
        elif "meta-item" in classes:
            self._meta_item_depth = 1
            self._meta_item_text = []

        if tag == "strong":
            self._strong_depth += 1
            if self._strong_depth == 1:
                self._strong_text = []
        elif tag == "code" and self._awaiting_target_code and not self.target:
            self._code_depth = 1
            self._target_text = []
        elif self._code_depth:
            self._code_depth += 1

        if tag == "table" and "portstable" in classes and not self._port_table_depth:
            self._port_table_depth = 1
            self.saw_port_table = True
        elif tag == "table" and self._port_table_depth:
            self._port_table_depth += 1
        elif tag == "tr" and self._port_table_depth:
            self._row = []
        elif tag == "td" and self._port_table_depth and self._row is not None:
            self._cell_depth = 1
            self._cell_text = []
        elif self._cell_depth:
            self._cell_depth += 1

    def handle_endtag(self, tag) -> None:
        tag = tag.lower()

        # Mirror handle_starttag: a stray ``</br>``, and the synthetic end tag
        # HTMLParser emits for the self-closing ``<br/>`` spelling, must not
        # close a container this parser never opened.
        if tag in VOID_ELEMENTS:
            return

        if self._meta_item_depth:
            self._meta_item_depth -= 1
            if self._meta_item_depth == 0:
                item_text = " ".join("".join(self._meta_item_text).split())
                label, separator, value = item_text.partition(":")
                if separator and label.strip():
                    self.metadata[label.strip().lower()] = value.strip()
                self._meta_item_text = []

        if self._cell_depth:
            if tag == "td" and self._cell_depth == 1:
                if self._row is not None:
                    self._row.append(" ".join("".join(self._cell_text).split()))
                self._cell_depth = 0
                self._cell_text = []
            elif self._cell_depth > 1:
                self._cell_depth -= 1

        if tag == "tr" and self._port_table_depth and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None
        elif tag == "table" and self._port_table_depth:
            self._port_table_depth -= 1

        if self._code_depth:
            if tag == "code" and self._code_depth == 1:
                self.target = "".join(self._target_text).strip()
                self._code_depth = 0
                self._awaiting_target_code = False
            elif self._code_depth > 1:
                self._code_depth -= 1

        if tag == "strong" and self._strong_depth:
            self._strong_depth -= 1
            if self._strong_depth == 0:
                label = " ".join("".join(self._strong_text).split()).rstrip(":")
                self._awaiting_target_code = label.lower() == "target"

    def handle_data(self, data) -> None:
        self.all_text.append(data)
        if self._strong_depth:
            self._strong_text.append(data)
        if self._code_depth:
            self._target_text.append(data)
        if self._cell_depth:
            self._cell_text.append(data)

        if self._meta_item_depth:
            self._meta_item_text.append(data)

    @property
    def report_family(self) -> Optional[str]:
        text = " ".join("".join(self.all_text).split()).lower()
        if "sa-tcpudp-pub scan report" in text:
            return "pub"
        if "sa-tcp-inf scan report" in text:
            return "inf"
        return None

    @property
    def has_signature(self) -> bool:
        return self.report_family is not None and (
            self.saw_port_table or self.saw_empty_marker
        )

    @property
    def has_tcp_scan_evidence(self) -> bool:
        reported_protocols = set()
        for row in self.rows:
            if not row or "/" not in row[0]:
                continue
            reported_protocols.add(row[0].split("/", 1)[1].strip().lower())
        if reported_protocols and "tcp" not in reported_protocols:
            return False

        if self.report_family == "pub":
            scan_type = self.metadata.get("scan type", "").strip().upper()
            return scan_type in TCP_SCAN_TYPES
        if self.report_family == "inf":
            scanner_mode = self.metadata.get("scanner", "").strip().lower()
            return scanner_mode in SA_TCP_INF_SCANNER_MODES
        return False


def _html_service_hints(value: str) -> Tuple[str, str]:
    service = _clean_hint(value)
    tunnel = ""
    if "/" in service:
        possible_service, possible_tunnel = service.rsplit("/", 1)
        if possible_tunnel in {"ssl", "tls"}:
            service = possible_service
            tunnel = possible_tunnel
    return service, tunnel


def parse_sa_scan_html(
    path: str, expected_target: str
) -> Optional[List[PortCandidate]]:
    """Parse one matching styled SA-SCAN HTML report."""

    parser = _StyledReportHTMLParser()
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            parser.feed(handle.read())
        parser.close()
    except (OSError, UnicodeError, ValueError):
        return None

    if not parser.has_signature or not parser.has_tcp_scan_evidence or not parser.target:
        return None
    if not _targets_equal(parser.target, expected_target):
        return None

    candidates = {}  # type: Dict[int, Dict[str, set]]
    for row in parser.rows:
        if len(row) < 4:
            continue
        port_protocol = row[0].strip().lower()
        if "/" not in port_protocol:
            continue
        port_text, protocol = port_protocol.split("/", 1)
        if protocol.strip() != "tcp" or row[1].strip().lower() != "open":
            continue
        service, tunnel = _html_service_hints(row[3])
        _add_candidate(candidates, port_text, service, tunnel)
    return _finalize_candidates(candidates)


def _local_xml_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _nmap_xml_matches_target(root: "xml.etree.ElementTree.Element", expected_target: str) -> bool:
    args = root.get("args", "")
    try:
        tokens = shlex.split(args)
    except ValueError:
        tokens = args.split()
    for token in tokens:
        if token.startswith("-"):
            continue
        if _targets_equal(token, expected_target):
            return True

    # Nmap marks a hostname supplied by the user as type="user".  PTR names
    # are intentionally excluded because they need not identify the target.
    for hostname in root.findall("./host/hostnames/hostname"):
        if hostname.get("type", "").lower() != "user":
            continue
        if _targets_equal(hostname.get("name", ""), expected_target):
            return True

    try:
        expected_ip = ipaddress.ip_address(expected_target.split("%", 1)[0])
    except ValueError:
        expected_ip = None
    if expected_ip is not None:
        for address in root.findall("./host/address"):
            if _targets_equal(address.get("addr", ""), expected_target):
                return True
    return False


def _nmap_xml_has_tcp_scan_evidence(root: "xml.etree.ElementTree.Element") -> bool:
    """Return true only when native Nmap XML describes a TCP port scan."""

    for scan_info in root.findall("./scaninfo"):
        if scan_info.get("protocol", "").strip().lower() == "tcp":
            return True

    args = root.get("args", "")
    try:
        tokens = shlex.split(args)
    except ValueError:
        tokens = args.split()
    tcp_scan_flags = {"-sT", "-sS"}
    if any(token in tcp_scan_flags for token in tokens):
        return True

    # This also supports minimal test/third-party XML that omitted scaninfo but
    # did retain reported ports.  State does not matter for scan-type evidence.
    for port_element in root.findall("./host/ports/port"):
        if port_element.get("protocol", "").strip().lower() == "tcp":
            return True
    return False


def parse_nmap_xml(
    path: str, expected_target: str
) -> Optional[List[PortCandidate]]:
    """Parse matching native Nmap XML, including a valid zero-host scan."""

    try:
        # The report is written by a scan of a target, so its parser must not
        # expand entities or fetch DTDs: defusedxml rejects both.
        root = SafeET.parse(path).getroot()
    except (OSError, SafeET.ParseError, ValueError):
        return None

    if _local_xml_name(root.tag).lower() != "nmaprun":
        return None
    if root.get("scanner", "nmap").lower() != "nmap":
        return None
    if not _nmap_xml_matches_target(root, expected_target):
        return None
    if not _nmap_xml_has_tcp_scan_evidence(root):
        return None

    candidates = {}  # type: Dict[int, Dict[str, set]]
    for host in root.findall("./host"):
        ports_element = host.find("ports")
        if ports_element is None:
            continue
        for port_element in ports_element.findall("port"):
            if port_element.get("protocol", "").lower() != "tcp":
                continue
            state = port_element.find("state")
            if state is None or state.get("state", "").lower() != "open":
                continue
            service = port_element.find("service")
            _add_candidate(
                candidates,
                port_element.get("portid"),
                service.get("name", "") if service is not None else "",
                service.get("tunnel", "") if service is not None else "",
            )
    return _finalize_candidates(candidates)


def detect_report_format(path: str) -> Optional[str]:
    """Return ``json``, ``html``, or ``xml`` from a path or a small sniff."""

    suffix = Path(path).suffix.lower()
    if suffix == ".json":
        return "json"
    if suffix in {".html", ".htm"}:
        return "html"
    if suffix == ".xml":
        return "xml"

    try:
        with open(path, "rb") as handle:
            prefix = handle.read(512).lstrip().lower()
    except OSError:
        return None
    if prefix.startswith((b"{", b"[")):
        return "json"
    if prefix.startswith(b"<?xml") or b"<nmaprun" in prefix:
        return "xml"
    if b"<html" in prefix or prefix.startswith(b"<!doctype html"):
        return "html"
    return None


def parse_report_candidates(
    path: str, expected_target: str
) -> Optional[List[PortCandidate]]:
    """Parse a supported report while retaining service and tunnel hints."""

    report_format = detect_report_format(str(path))
    if report_format == "json":
        return parse_sa_scan_json(str(path), expected_target)
    if report_format == "html":
        return parse_sa_scan_html(str(path), expected_target)
    if report_format == "xml":
        return parse_nmap_xml(str(path), expected_target)
    return None


def parse_report(path: str, expected_target: str) -> Optional[List[int]]:
    """Return sorted unique open TCP ports, ``[]`` for valid-empty, or None."""

    candidates = parse_report_candidates(path, expected_target)
    if candidates is None:
        return None
    return [candidate.port for candidate in candidates]


def select_report(
    report_paths: Iterable[str], expected_target: str
) -> Optional[SelectedReport]:
    """Select one matching report, preferring JSON over HTML over Nmap XML."""

    # Normalize early so malformed caller input cannot accidentally match a
    # malformed report target.
    target = normalize_target(expected_target)
    unique_paths = []  # type: List[str]
    seen = set()
    for item in report_paths:
        path = os.fspath(item)
        canonical = os.path.abspath(path)
        if canonical in seen:
            continue
        seen.add(canonical)
        unique_paths.append(path)

    formats = {}  # type: Dict[str, Optional[str]]
    for path in unique_paths:
        formats[path] = detect_report_format(path)

    for preferred_format in ("json", "html", "xml"):
        for path in unique_paths:
            if formats[path] != preferred_format:
                continue
            candidates = parse_report_candidates(path, target)
            if candidates is not None:
                return SelectedReport(
                    path,
                    preferred_format,
                    tuple(candidates),
                )
    return None


def parse_reports(
    report_paths: Iterable[str], expected_target: str
) -> Optional[List[int]]:
    """Return ports from the preferred matching report or ``None``."""

    selected = select_report(report_paths, expected_target)
    if selected is None:
        return None
    return [candidate.port for candidate in selected.candidates]


def discover_report_paths(
    directory: str = ".", expected_target: Optional[str] = None
) -> List[str]:
    """List immediate report candidates, putting standard names first."""

    base = Path(directory)
    paths = []  # type: List[Path]
    try:
        for item in base.iterdir():
            if item.is_file() and item.suffix.lower() in {
                ".json",
                ".html",
                ".htm",
                ".xml",
            }:
                paths.append(item)
    except OSError:
        return []

    exact_names = set()
    if expected_target:
        try:
            target = normalize_target(expected_target)
            exact_names = {
                target + ".portscan.json",
                target + ".portscan.html",
            }
        except ValueError:
            pass
    paths.sort(key=lambda path: (path.name not in exact_names, path.name.lower()))
    return [str(path) for path in paths]


def write_candidates(path: str, candidates: Iterable[PortCandidate]) -> None:
    """Write deterministic, headerless candidate-port TSV output."""

    merged = {}  # type: Dict[int, Dict[str, set]]
    for candidate in candidates:
        for service in candidate.services or ("",):
            _add_candidate(merged, candidate.port, service, "")
        for tunnel in candidate.tunnels:
            _add_candidate(merged, candidate.port, "", tunnel)
        if not candidate.services and not candidate.tunnels:
            _add_candidate(merged, candidate.port)

    lines = []
    for candidate in _finalize_candidates(merged):
        lines.append(
            "{}\t{}\t{}".format(
                candidate.port,
                ",".join(candidate.services),
                ",".join(candidate.tunnels),
            )
        )
    _atomic_write_lines(path, lines)


def read_ports(path: str) -> List[int]:
    """Read the first TSV/whitespace column as a sorted unique port list."""

    ports = set()
    with open(path, "r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            token = stripped.split("\t", 1)[0].split(None, 1)[0]
            try:
                port = int(token)
            except ValueError as exc:
                raise ValueError(
                    "invalid port on line {} of {}".format(line_number, path)
                ) from exc
            if not 1 <= port <= 65535:
                raise ValueError(
                    "port out of range on line {} of {}".format(line_number, path)
                )
            ports.add(port)
    return sorted(ports)


def build_endpoint_url(host: str, port: int, scheme: str) -> str:
    """Build a normalized endpoint URL, including correct IPv6 brackets."""

    canonical_host = normalize_target(host)
    normalized_scheme = str(scheme).strip().lower()
    if normalized_scheme not in {"http", "https"}:
        raise ValueError("scheme must be http or https")
    try:
        number = int(port)
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid port: {}".format(port)) from exc
    if not 1 <= number <= 65535:
        raise ValueError("port out of range: {}".format(port))

    url_host = canonical_host
    try:
        ip = ipaddress.ip_address(canonical_host.split("%", 1)[0])
    except ValueError:
        ip = None
    if ip is not None and ip.version == 6:
        url_host = "[{}]".format(canonical_host.replace("%", "%25"))

    default_port = 80 if normalized_scheme == "http" else 443
    authority = url_host if number == default_port else "{}:{}".format(url_host, number)
    return "{}://{}".format(normalized_scheme, authority)


def default_http_probe(url: str, timeout: float) -> bool:
    """Return true when an HTTP/1.x response is received from an endpoint.

    Certificate validation is disabled for discovery so self-signed and
    privately issued HTTPS services are still found.  The URL hostname is used
    by ``HTTPSConnection`` for both DNS resolution and TLS SNI.
    """

    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        return False

    # RFC 6874 requires a scoped IPv6 zone delimiter to be escaped as `%25` in
    # a URL.  Socket APIs require the original `%` form, so decode only at the
    # connection boundary while leaving the emitted endpoint URL standards-
    # compliant.
    connection_host = parsed.hostname.replace("%25", "%")
    connection = None
    try:
        if parsed.scheme == "https":
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            try:
                context.set_alpn_protocols(["http/1.1"])
            except (AttributeError, NotImplementedError):
                pass
            # Probing a target's own HTTPS service: its certificate is often
            # self-signed, and only reachability is recorded, never trusted.
            connection = http.client.HTTPSConnection(  # nosemgrep: python.lang.security.audit.httpsconnection-detected
                connection_host,
                port,
                timeout=float(timeout),
                context=context,
            )
        else:
            connection = http.client.HTTPConnection(
                connection_host,
                port,
                timeout=float(timeout),
            )

        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        connection.request(
            "GET",
            path,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "*/*",
                "Range": "bytes=0-0",
                "Connection": "close",
            },
        )
        response = connection.getresponse()
        # getresponse() returning proves that a syntactically valid HTTP status
        # line was received.  Authentication failures, redirects, and errors
        # are all web-service hits.
        return response.status is not None
    except (OSError, ssl.SSLError, http.client.HTTPException, ValueError):
        return False
    finally:
        if connection is not None:
            try:
                connection.close()
            except OSError:
                pass


def _coerce_ports(ports: Iterable[int]) -> List[int]:
    normalized = set()
    for item in ports:
        value = item.port if hasattr(item, "port") else item
        try:
            number = int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid port: {}".format(value)) from exc
        if not 1 <= number <= 65535:
            raise ValueError("port out of range: {}".format(value))
        normalized.add(number)
    return sorted(normalized)


def probe_ports(
    host: str,
    ports: Iterable[int],
    timeout: float = DEFAULT_TIMEOUT,
    max_workers: Optional[int] = None,
    requester: Optional[Callable[[str, float], bool]] = None,
) -> List[str]:
    """Probe both HTTPS and HTTP concurrently on every supplied TCP port.

    ``requester`` is injectable for callers and tests.  It receives ``(url,
    timeout)`` and should return truthy only after receiving an HTTP response.
    Exceptions from one request are treated as a miss and never prevent the
    other scheme or ports from being probed.
    """

    canonical_host = normalize_target(host)
    candidate_ports = _coerce_ports(ports)
    try:
        timeout_value = float(timeout)
    except (TypeError, ValueError) as exc:
        raise ValueError("timeout must be a number") from exc
    if timeout_value <= 0:
        raise ValueError("timeout must be greater than zero")

    tasks = []  # type: List[Tuple[int, str, str]]
    for port in candidate_ports:
        # HTTPS is submitted first as a useful hint for modern services, but
        # HTTP is always submitted too, even when HTTPS succeeds.
        for scheme in ("https", "http"):
            tasks.append((port, scheme, build_endpoint_url(canonical_host, port, scheme)))
    if not tasks:
        return []

    if max_workers is None:
        workers = min(DEFAULT_MAX_WORKERS, len(tasks))
    else:
        try:
            workers = int(max_workers)
        except (TypeError, ValueError) as exc:
            raise ValueError("max_workers must be an integer") from exc
        if workers <= 0:
            raise ValueError("max_workers must be greater than zero")
        workers = min(workers, len(tasks))

    request = requester or default_http_probe
    hits = []  # type: List[Tuple[int, str, str]]
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        future_tasks = {
            executor.submit(request, url, timeout_value): (port, scheme, url)
            for port, scheme, url in tasks
        }
        for future in concurrent.futures.as_completed(future_tasks):
            task = future_tasks[future]
            try:
                matched = bool(future.result())
            except Exception:
                matched = False
            if matched:
                hits.append(task)

    scheme_order = {"https": 0, "http": 1}
    hits.sort(key=lambda item: (item[0], scheme_order[item[1]], item[2]))
    return [url for _, _, url in hits]


def _atomic_write_lines(path: str, lines: Iterable[str]) -> None:
    destination = os.path.abspath(path)
    parent = os.path.dirname(destination) or os.getcwd()
    os.makedirs(parent, exist_ok=True)
    handle = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=parent,
            prefix="." + os.path.basename(destination) + ".",
            suffix=".tmp",
            delete=False,
        ) as handle:
            for line in lines:
                handle.write(str(line).rstrip("\n") + "\n")
        # The with block has closed (and so flushed) the file here.
        os.replace(handle.name, destination)
    except Exception:
        if handle is not None:
            try:
                os.unlink(handle.name)
            except OSError:
                pass
        raise


def _build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Parse port-scan reports and probe discovered HTTP services"
    )
    subparsers = parser.add_subparsers(dest="command")

    parse_parser = subparsers.add_parser(
        "parse", help="select and parse a matching port-scan report"
    )
    parse_parser.add_argument("--target", required=True, help="target URL/domain/IP")
    parse_parser.add_argument("--output", required=True, help="candidate-port TSV file")
    parse_parser.add_argument(
        "reports",
        nargs="*",
        help="JSON/HTML/XML reports; defaults to reports in the current directory",
    )

    probe_parser = subparsers.add_parser(
        "probe", help="probe HTTP and HTTPS on every candidate port"
    )
    probe_parser.add_argument("--target", required=True, help="target URL/domain/IP")
    probe_parser.add_argument("--ports", required=True, help="candidate-port TSV file")
    probe_parser.add_argument("--output", required=True, help="responsive URL file")
    probe_parser.add_argument(
        "--timeout", type=float, default=DEFAULT_TIMEOUT, help="per-request timeout"
    )
    probe_parser.add_argument(
        "--workers",
        type=int,
        default=None,
        help="maximum concurrent HTTP probes",
    )
    return parser


def _run_parse_command(args) -> int:
    try:
        target = normalize_target(args.target)
    except ValueError as exc:
        print("web service discovery: {}".format(exc), file=sys.stderr)
        return EXIT_ERROR

    reports = args.reports or discover_report_paths(os.getcwd(), target)
    try:
        selected = select_report(reports, target)
        if selected is None:
            _atomic_write_lines(args.output, [])
            return EXIT_NO_MATCH
        write_candidates(args.output, selected.candidates)
        return EXIT_OK
    except (OSError, ValueError) as exc:
        print("web service discovery: {}".format(exc), file=sys.stderr)
        return EXIT_ERROR


def _run_probe_command(args) -> int:
    try:
        ports = read_ports(args.ports)
        endpoints = probe_ports(
            args.target,
            ports,
            timeout=args.timeout,
            max_workers=args.workers,
        )
        _atomic_write_lines(args.output, endpoints)
        return EXIT_OK
    except (OSError, ValueError) as exc:
        print("web service discovery: {}".format(exc), file=sys.stderr)
        return EXIT_ERROR


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_argument_parser()
    args = parser.parse_args(argv)
    if args.command == "parse":
        return _run_parse_command(args)
    if args.command == "probe":
        return _run_probe_command(args)
    parser.print_help(sys.stderr)
    return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main() if common.require_dispatched_aiuser("web_service_discovery.py") else 77)
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
