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
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from web_service_discovery import (  # noqa: E402
    build_endpoint_url,
    default_http_probe,
    normalize_target,
    parse_report,
    parse_reports,
    probe_ports,
)


class WebServiceDiscoveryTests(unittest.TestCase):
    def write_fixture(self, directory, name, content):
        path = Path(directory) / name
        path.write_text(content, encoding="utf-8")
        return path

    def write_json_fixture(
        self,
        directory,
        name,
        target,
        ports,
        scan_type="TCP",
        exit_code=0,
    ):
        return self.write_fixture(
            directory,
            name,
            json.dumps(
                {
                    "meta": {
                        "target": target,
                        "scan_type": scan_type,
                        "exit_code": exit_code,
                    },
                    "hosts": [
                        {
                            "status": "up",
                            "addresses": [
                                {"addr": "192.0.2.10", "addrtype": "ipv4"}
                            ],
                            "hostnames": [{"name": target, "type": "user"}],
                            "ports": ports,
                        }
                    ],
                }
            ),
        )

    def test_sa_scan_json_filters_to_open_tcp_ports_and_matches_target(self):
        ports = [
            {
                "protocol": "tcp",
                "port": 22,
                "state": "open",
                "service": {"name": "ssh", "tunnel": None},
            },
            {
                "protocol": "tcp",
                "port": 8080,
                "state": "open",
                "service": {"name": "http-proxy", "tunnel": None},
            },
            {
                "protocol": "tcp",
                "port": 8080,
                "state": "open",
                "service": {"name": "unknown", "tunnel": None},
            },
            {
                "protocol": "tcp",
                "port": 443,
                "state": "filtered",
                "service": {"name": "https", "tunnel": None},
            },
            {
                "protocol": "udp",
                "port": 53,
                "state": "open",
                "service": {"name": "domain", "tunnel": None},
            },
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            report = self.write_json_fixture(
                tmpdir,
                "example.test.portscan.json",
                "Example.Test",
                ports,
            )

            self.assertEqual(
                parse_report(report, "https://example.test:8443/contact"),
                [22, 8080],
            )
            self.assertIsNone(parse_report(report, "other.test"))

    def test_valid_zero_port_json_is_distinct_from_invalid_report(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            empty_json = self.write_json_fixture(
                tmpdir,
                "example.test.portscan.json",
                "example.test",
                [],
            )
            fallback_html = self.write_fixture(
                tmpdir,
                "example.test.portscan.html",
                self.sa_scan_html("example.test", [(8080, "tcp", "open", "http-alt")]),
            )

            self.assertEqual(parse_report(empty_json, "example.test"), [])
            self.assertEqual(
                parse_reports([fallback_html, empty_json], "example.test"),
                [],
            )

    @staticmethod
    def sa_scan_html(
        target,
        rows,
        scan_type="TCP",
        report_title="SA-TCPUDP-PUB Scan Report",
        scanner=None,
        empty_marker=False,
    ):
        rendered_rows = "".join(
            "<tr>"
            f"<td>{port}/{protocol}</td>"
            f"<td><span class=\"badge {state}\">{state}</span></td>"
            "<td>fixture-reason</td>"
            f"<td><span>{service}</span></td>"
            "<td></td>"
            "</tr>"
            for port, protocol, state, service in rows
        )
        scan_type_html = (
            f'<div class="meta-item"><strong>Scan Type:</strong> {scan_type}</div>'
            if scan_type is not None
            else ""
        )
        scanner_html = (
            f'<div class="meta-item"><strong>Scanner:</strong> {scanner}</div>'
            if scanner is not None
            else ""
        )
        ports_html = (
            '<p class="no-ports">No open TCP ports reported.</p>'
            if empty_marker
            else f"""<table class="portstable">
        <thead>
          <tr><th>Port</th><th>State</th><th>Reason</th><th>Service</th><th>Details / CPE</th></tr>
        </thead>
        <tbody>{rendered_rows}</tbody>
      </table>"""
        )
        return f"""<!doctype html>
<html>
  <head>
    <style>
      .portstable td {{ border: 1px solid #ddd; }}
      .badge.open {{ color: green; }}
    </style>
  </head>
  <body>
    <div class="report-title">{report_title}</div>
    <div class="meta">
      <div class="meta-item"><strong>Target:</strong> <code>{target}</code></div>
      {scan_type_html}
      {scanner_html}
    </div>
    <div class="hostblock">
      {ports_html}
    </div>
  </body>
</html>
"""

    def test_styled_sa_scan_html_extracts_open_tcp_ports(self):
        html = self.sa_scan_html(
            "example.test",
            [
                (80, "tcp", "open", "http"),
                (3000, "tcp", "open", "ppp"),
                (8443, "tcp", "open", "https-alt"),
                (22, "tcp", "filtered", "ssh"),
                (53, "udp", "open", "domain"),
            ],
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            report = self.write_fixture(
                tmpdir, "example.test.portscan.html", html
            )
            self.assertEqual(
                parse_report(report, "example.test"),
                [80, 3000, 8443],
            )

    def test_styled_sa_scan_html_survives_void_tags(self):
        # `<br>` and `<img ...>` fire handle_starttag but never handle_endtag,
        # so the depth counters used to stay raised: a cell holding a void tag
        # was dropped (shifting the row out of recognition) and a void tag in
        # the metadata block unbalanced it far enough that the whole parse
        # returned nothing. EmailGrab then treated that empty parse as
        # authoritative and silently crawled only 80/443.
        base = self.sa_scan_html(
            "example.test",
            [(80, "tcp", "open", "http"), (8443, "tcp", "open", "https-alt")],
        )
        variants = {
            "cell": base.replace("<td>80/tcp</td>", "<td>80/tcp<br></td>"),
            "metadata": base.replace(
                "<code>example.test</code>", "<code>example.test</code><br>"
            ),
            "service": base.replace(
                "<td><span>http</span></td>",
                '<td><img src="i.png" alt=""><span>http</span><br>1.1<br/></td>',
            ),
        }

        for name, html in variants.items():
            with self.subTest(void_tag_in=name):
                with tempfile.TemporaryDirectory() as tmpdir:
                    report = self.write_fixture(
                        tmpdir, "example.test.portscan.html", html
                    )
                    self.assertEqual(
                        parse_report(report, "example.test"), [80, 8443]
                    )

    def test_nmap_xml_extracts_open_tcp_ports_regardless_of_service_name(self):
        xml = """<?xml version="1.0"?>
<nmaprun scanner="nmap" args="nmap -Pn -sT example.test">
  <scaninfo type="connect" protocol="tcp" numservices="1000" services="1-1000"/>
  <host>
    <status state="up" reason="syn-ack"/>
    <address addr="192.0.2.10" addrtype="ipv4"/>
    <hostnames><hostname name="example.test" type="user"/></hostnames>
    <ports>
      <port protocol="tcp" portid="443">
        <state state="open" reason="syn-ack"/>
        <service name="https"/>
      </port>
      <port protocol="tcp" portid="3000">
        <state state="open" reason="syn-ack"/>
        <service name="ppp"/>
      </port>
      <port protocol="tcp" portid="80">
        <state state="closed" reason="conn-refused"/>
        <service name="http"/>
      </port>
      <port protocol="udp" portid="53">
        <state state="open" reason="udp-response"/>
        <service name="domain"/>
      </port>
    </ports>
  </host>
</nmaprun>
"""

        with tempfile.TemporaryDirectory() as tmpdir:
            report = self.write_fixture(tmpdir, "nmap.xml", xml)
            self.assertEqual(
                parse_report(report, "example.test"),
                [443, 3000],
            )

    def test_parse_reports_prefers_json_and_deduplicates_ports(self):
        json_ports = [
            {"protocol": "tcp", "port": 8443, "state": "open"},
            {"protocol": "tcp", "port": 80, "state": "open"},
            {"protocol": "tcp", "port": 8443, "state": "open"},
        ]
        html = self.sa_scan_html(
            "example.test",
            [(80, "tcp", "open", "http"), (8080, "tcp", "open", "http-alt")],
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            json_report = self.write_json_fixture(
                tmpdir,
                "example.test.portscan.json",
                "example.test",
                json_ports,
            )
            html_report = self.write_fixture(
                tmpdir, "example.test.portscan.html", html
            )

            self.assertEqual(
                parse_reports(
                    [html_report, json_report, json_report],
                    "example.test",
                ),
                [80, 8443],
            )

    def test_parse_reports_falls_back_from_mismatched_json_to_matching_html(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            wrong_json = self.write_json_fixture(
                tmpdir,
                "other.test.portscan.json",
                "other.test",
                [{"protocol": "tcp", "port": 443, "state": "open"}],
            )
            matching_html = self.write_fixture(
                tmpdir,
                "example.test.portscan.html",
                self.sa_scan_html(
                    "example.test", [(8080, "tcp", "open", "http-alt")]
                ),
            )

            self.assertEqual(
                parse_reports([wrong_json, matching_html], "example.test"),
                [8080],
            )

    def test_normalize_target_and_endpoint_url_format_ipv6(self):
        self.assertEqual(
            normalize_target("https://[2001:DB8::1]:8443/contact"),
            "2001:db8::1",
        )
        self.assertEqual(
            build_endpoint_url("2001:db8::1", 8443, "https"),
            "https://[2001:db8::1]:8443",
        )
        self.assertEqual(
            build_endpoint_url("[2001:db8::1]", 8080, "http"),
            "http://[2001:db8::1]:8080",
        )

    def test_probe_ports_attempts_both_schemes_for_every_unique_open_port(self):
        calls = []
        live_urls = {
            "https://example.test:8080",
            "http://example.test:8080",
            "https://example.test:8443",
        }

        def fake_requester(url, timeout):
            calls.append((url, timeout))
            return url in live_urls

        endpoints = probe_ports(
            "example.test",
            [8443, 8080, 8443],
            timeout=1.25,
            max_workers=1,
            requester=fake_requester,
        )

        expected_attempts = {
            "https://example.test:8080",
            "http://example.test:8080",
            "https://example.test:8443",
            "http://example.test:8443",
        }
        self.assertEqual({url for url, _ in calls}, expected_attempts)
        self.assertEqual(len(calls), len(expected_attempts))
        self.assertTrue(all(timeout == 1.25 for _, timeout in calls))
        self.assertEqual(set(endpoints), live_urls)

    def test_udp_only_sa_scan_json_and_html_are_not_authoritative(self):
        udp_port = {
            "protocol": "udp",
            "port": 53,
            "state": "open",
            "service": {"name": "domain", "tunnel": None},
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            json_report = self.write_json_fixture(
                tmpdir,
                "example.test.portscan.json",
                "example.test",
                [udp_port],
                scan_type="UDP",
            )
            html_report = self.write_fixture(
                tmpdir,
                "example.test.portscan.html",
                self.sa_scan_html(
                    "example.test",
                    [(53, "udp", "open", "domain")],
                    scan_type="UDP",
                ),
            )

            self.assertIsNone(parse_report(json_report, "example.test"))
            self.assertIsNone(parse_report(html_report, "example.test"))
            self.assertIsNone(
                parse_reports([json_report, html_report], "example.test")
            )

    def test_nonzero_exit_sa_scan_json_is_invalid(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            report = self.write_json_fixture(
                tmpdir,
                "example.test.portscan.json",
                "example.test",
                [{"protocol": "tcp", "port": 8080, "state": "open"}],
                exit_code=2,
            )

            self.assertIsNone(parse_report(report, "example.test"))

    def test_sa_tcp_inf_json_accepts_open_and_empty_tcp_results(self):
        def report_data(ports):
            return {
                "meta": {
                    "target": "example.test",
                    "scanner": "socket",
                    "module": "SA-TCP-INF",
                    "module_name": "INFRA Portscan SA-TCP-INF",
                    "command": ["tcp_port_scanner.py", "example.test"],
                },
                "summary": {"open_ports_count": len(ports)},
                "hosts": [
                    {
                        "status": "up" if ports else "unknown",
                        "hostnames": [
                            {"name": "example.test", "type": "user"}
                        ],
                        "ports": ports,
                    }
                ],
            }

        with tempfile.TemporaryDirectory() as tmpdir:
            populated = self.write_fixture(
                tmpdir,
                "tcp_scan_example.test.json",
                json.dumps(
                    report_data(
                        [
                            {
                                "protocol": "tcp",
                                "port": 3000,
                                "state": "open",
                                "service": {"name": "unknown"},
                                "sources": {"socket": True},
                            }
                        ]
                    )
                ),
            )
            empty = self.write_fixture(
                tmpdir,
                "tcp_scan_empty_example.test.json",
                json.dumps(report_data([])),
            )

            self.assertEqual(parse_report(populated, "example.test"), [3000])
            self.assertEqual(parse_report(empty, "example.test"), [])

    def test_sa_tcp_inf_html_accepts_open_and_empty_tcp_results(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            populated = self.write_fixture(
                tmpdir,
                "tcp_scan_example.test.html",
                self.sa_scan_html(
                    "example.test",
                    [(3000, "tcp", "open", "Unknown")],
                    scan_type=None,
                    report_title="SA-TCP-INF Scan Report",
                    scanner="socket",
                ),
            )
            empty = self.write_fixture(
                tmpdir,
                "tcp_scan_empty_example.test.html",
                self.sa_scan_html(
                    "example.test",
                    [],
                    scan_type=None,
                    report_title="SA-TCP-INF Scan Report",
                    scanner="socket",
                    empty_marker=True,
                ),
            )

            self.assertEqual(parse_report(populated, "example.test"), [3000])
            self.assertEqual(parse_report(empty, "example.test"), [])

    def test_scoped_ipv6_url_is_decoded_for_http_connection(self):
        url = build_endpoint_url("fe80::1%eth0", 8080, "http")
        self.assertEqual(url, "http://[fe80::1%25eth0]:8080")

        response = mock.Mock(status=204)
        connection = mock.Mock()
        connection.getresponse.return_value = response

        with mock.patch(
            "web_service_discovery.http.client.HTTPConnection",
            return_value=connection,
        ) as connection_class:
            self.assertTrue(default_http_probe(url, 1.5))

        connection_class.assert_called_once_with(
            "fe80::1%eth0",
            8080,
            timeout=1.5,
        )
        connection.request.assert_called_once()
        connection.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
