<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
<!--
VANTAGE / INFRA AI OU PROJECT NOTICE
Project-maintained VAPT integration by Andrea Bodei and INFRA AI OU for the
VANTAGE project under the European Commission DIGITAL programme.
AUTHORIZED USE ONLY: governments, companies, professionals, and other entities
may use these tools only with explicit permission to perform VAPT against each
specific target and only within the approved scope and rules of engagement.
This repository grants no explicit or implicit authorization to test any target.
Andrea Bodei, INFRA AI OU, the VANTAGE project, the DIGITAL programme, and the
European Commission disclaim responsibility for unauthorized use or misuse.
See PROJECT_NOTICE.md; applicable licenses and upstream notices remain authoritative.
-->

# Email Finder Suite

## Authorization and target policy

VANTAGE VAPT is operated only in **authorized engagements** — for military as
well as corporate clients. The command-line tools apply **no target
restriction**: they scan or attack whatever target the operator directs them
at, and ensuring authorization for that target is the operator's
responsibility. The sole target denylist — loopback/local addresses and the
`andreabodei.com`, `infrascan.net` and `haxor.ai` domains (VANTAGE's own
infrastructure) — is enforced **only in the MUUUUI web UI and its API**
(Security → Remote Scans / Scanboard / Hackboard), never in the CLI.

**Copyright (c) 2026-2036 Andrea Bodei - info at andreabodei.com**

## Summary

EmailGrab coordinates multiple public-source collectors, optional subdomain
expansion, web-service discovery, normalized email output, and managed
progress through the installed `emailgrab` command.

## Topics

- [Overview](#overview)
- [Directory structure](#directory-structure)
- [Tools included](#tools-included)
- [Address recognition](#address-recognition)
- [Quick start](#quick-start)
- [Main scripts](#main-scripts)
- [Private collector components](#private-collector-components)
- [Setup scripts](#setup-scripts)
- [Output and results](#output-and-results)
- [Security considerations](#security-considerations)
- [Troubleshooting](#troubleshooting)
- [Performance](#performance)
- [Integration](#integration)
- [License](#license)
- [EmailGrab Python environment](#emailgrab-python-environment)
- [VANTAGE Python environment standard](#vantage-python-environment-standard)

## Overview

The Email Finder Suite is a comprehensive collection of tools for discovering email addresses from multiple sources. This suite provides powerful email discovery capabilities for legitimate security assessments, contact information gathering, and compliance checking.

## Directory Structure

```
emailgrab/
├── README.md                    # This file - main documentation
├── installer.sh                 # Core dependency installer
├── run_enumeration.sh           # Main execution script
├── scripts/                     # All Python and shell scripts
│   ├── email_checker.py          # Port-aware web collector
│   ├── whois_email_checker.py
│   ├── search_email_checker.py
│   ├── gpg_email_checker.py
│   ├── github_email_checker.py
│   ├── extra_sources.py
│   ├── smtp_permutation_checker.py # Private helper, outside the normal pipeline
│   ├── emailharvester_checker.py
│   ├── theharvester_checker.py
│   ├── web_email_finder.py
│   ├── emailgrab_common.py       # Shared extraction, normalization, reports
│   ├── email_result_merger.py
│   ├── subdomain_result_parser.py
│   ├── web_service_discovery.py
│   ├── web_endpoint_runner.py
│   ├── test_working_tools.py
│   ├── run_*_checker.sh          # Private collector launchers
│   ├── setup_*.sh                # Private installation helpers
│   └── README_*.md               # Collector, runner, and setup guides
├── data/                        # Data files and test results
│   ├── requirements.txt
│   ├── *.txt, *.csv, *.json
│   └── test data files
├── reports/                     # Documentation and reports
│   ├── README.md                 # Current report/runtime contract
│   ├── *.md report files
│   └── integration reports
├── tests/                       # Cheap local unit tests
│   ├── test_emailgrab_local.py
│   ├── test_subdomain_report_reuse.py
│   └── test_web_service_discovery.py
└── memory/                      # Maintainer workflow and progress notes
```

## Tools Included

### 1. Subdomain Discovery Integration
- **Purpose**: Discovers subdomains for each original target after the original target email scan, then expands the email scan to those subdomains
- **Features**: Uses `/opt/infrascan/bin/subdomain` as a nested private worker after EmailGrab's one dispatcher transition; parses text/JSON output and deduplicates discovered subdomains
- **Default**: Enabled through the `subdomains` tool; discovered subdomains are searched with the enabled tools among `web`, `whois`, and `webfinder`. Outside `--full`, skip with `--skip-tools subdomains`; `--full` always retains the expansion pass and runs every enabled email collector on each discovered host

### 2. Web Email Checker (`scripts/email_checker.py`)
- **Purpose**: Crawls website directories and extracts email addresses from all pages
- **Features**: Keeps the normal HTTPS/443 and HTTP/80 crawl seeds, discovers additional web endpoints from every open TCP port through a reusable port-scan report, and uses multi-threaded email extraction and validation
- **Documentation**: `scripts/README_email_checker.md`

### 3. Whois Email Checker (`scripts/whois_email_checker.py`)
- **Purpose**: Extracts email addresses from whois data for domain registration information
- **Features**: Domain and IP whois queries, email validation, multiple output formats
- **Documentation**: `scripts/README_whois_email_checker.md`

### 4. Search Engine Email Checker (`scripts/search_email_checker.py`)
- **Purpose**: Searches Google, DuckDuckGo, and Yahoo for email addresses related to a domain
- **Features**: Multi-search engine support, rate limiting, comprehensive reporting
- **Engine coverage**: Google, DuckDuckGo and Yahoo are the only implemented engines and the only ones accepted by `--engines`. Any other name is reported with a warning instead of being dropped in silence, and a run whose every requested engine is unsupported exits non-zero rather than reporting success with zero results.
- **Documentation**: `scripts/README_search_email_checker.md`

### 5. GPG/PGP Email Checker (`scripts/gpg_email_checker.py`)
- **Purpose**: Searches GPG key servers for email addresses associated with a domain
- **Features**: Multi-server support, key metadata extraction, email validation
- **Documentation**: `scripts/README_gpg_email_checker.md`

### 6. GitHub Email Checker (`scripts/github_email_checker.py`)
- **Purpose**: Searches public GitHub code and commit metadata for email addresses belonging to the target domain
- **Features**: Target-domain filtering, author/committer and commit-message extraction, managed-credential API code search when configured, public web fallback, multiple output formats
- **Documentation**: `scripts/README_github_email_checker.md`

### 7. EmailHarvester Email Checker (`scripts/emailharvester_checker.py`)
- **Purpose**: Uses EmailHarvester to find email addresses associated with a domain
- **Features**: EmailHarvester integration, comprehensive email discovery, multiple outputs
- **Documentation**: `scripts/README_emailharvester_checker.md`

### 8. TheHarvester Email Checker (`scripts/theharvester_checker.py`)
- **Purpose**: Uses TheHarvester to find email addresses associated with a domain
- **Features**: TheHarvester integration, comprehensive email discovery, multiple outputs
- **Documentation**: `scripts/README_theharvester_checker.md`

### 9. Web Email Finder (`scripts/web_email_finder.py`)
- **Purpose**: Finds email addresses by scraping websites and searching for email patterns
- **Features**: Reliable web scraping, pattern matching, multiple output formats
- **Documentation**: `scripts/README_web_email_finder.md`

### 10. Test Working Tools (`scripts/test_working_tools.py`)
- **Purpose**: Tests all email finder tools to verify functionality
- **Features**: Automated testing, performance measurement, error detection
- **Documentation**: `scripts/README_test_working_tools.md`

### 11. Email Result Merger (`scripts/email_result_merger.py`)
- **Purpose**: Merges collector output with exact email validation and source attribution
- **Features**: Ignores headers/comments, deduplicates, emits source maps, exports CSV safely
- **Banner filtering**: Copyright/boilerplate lines are dropped, but a line that is itself a valid address is always kept — published contacts such as `copyright@github.com` and `dmca-copyright@bbc.co.uk` survive the merge.

### 12. Extra Passive Sources (`scripts/extra_sources.py`)

The default `extra` module collects email evidence from crt.sh certificate
records, security.txt contacts, DNS SOA administrator records, and RDAP domain
responses. Its Hunter.io adapter is optional and requires a credential in the
managed worker environment; setting `HUNTER_API_KEY` in the invoking shell does
not pass it through the dispatcher. Unavailable sources remain visible in the
collector's diagnostics. Select it with:

```bash
/usr/bin/emailgrab example.com --tools extra
```

### 13. SMTP Permutation Helper (`scripts/smtp_permutation_checker.py`)

This source helper generates role addresses and name-based candidate addresses.
Its explicit `--verify` mode can test recipients with SMTP `RCPT TO` and detects
catch-all acceptance. It is not part of the default pipeline, has no public
dispatcher command or `--tools` name, and is guarded as a private component.
Its candidates must not be described as discovered or verified mailboxes merely
because generation succeeded.

## Address Recognition

Extraction and validation live in `scripts/emailgrab_common.py` and are shared
by every collector.

- **Internationalized domains**: Addresses on IDN domains (`kontakt@münchen.de`)
  and on punycode TLDs (`info@example.xn--p1ai`) are recognized. A target given
  in either spelling matches addresses written in the other, because both are
  folded to one form before comparison. Local-parts are still ASCII-only;
  SMTPUTF8 local-parts are not recognized.
- **Non-address `@` patterns**: Strings that are structurally address-like but
  never mailboxes are excluded — retina/asset filenames (`logo@2x.png`,
  `icon@1.5x.webp`), any candidate whose "TLD" is an asset extension
  (`png`, `jpg`, `svg`, `webp`, `css`, `js`, `woff2`, …), and SSH clone-URL
  users on the known code hosts (`git@github.com`, `git@gitlab.com`). Other
  addresses on those hosts are unaffected.

## Quick Start

### 1. Installation

```bash
cd /path/to/VAPT
sudo ./installer.sh --only INFO
```

The installer creates or reuses the component-scoped
`/home/aiuser/.local/share/vantage/emailgrab/venv`; dependency
installation is always executed as `aiuser`, even when the installer was
started by root or a different account. TheHarvester is the intentional
dependency-conflict exception: it remains isolated at
`~aiuser/.local/share/vantage/theharvester/venv`, and its private command is
exposed under `/home/aiuser/.local/bin`. The workspace installer creates,
installs into, validates, and invokes that application environment as `aiuser`.
The setup scripts in `scripts/` are private installer components and fail
closed when invoked through an unmanaged identity.
The scoped environment installs Requests, Beautiful Soup, urllib3, lxml, and
the pinned EmailHarvester dependency from `data/requirements.txt`. The other
collectors are project scripts; they are not additional public commands.
The installer also provisions WHOIS and collector-specific Python requirements.
The GPG collector queries keyserver web endpoints; DNS and port-discovery
integration uses the separate INFO/SA-SCAN prerequisites described below.
Tor scans also require the preinstalled `torproxy` command and a running Tor
SOCKS service on `127.0.0.1:9050`.

Subdomain expansion requires the separate Subdomain Finder installation;
EmailGrab's own installer does not install it. From this project directory, the
parent OSINT installer installs the projects in the required order:

```bash
cd /path/to/VAPT
sudo ./installer.sh --only INFO
```

That installation publishes `/usr/bin/subdomain` and `/usr/bin/domainscan` for
operators. During an EmailGrab run, nested expansion stays inside the existing
dispatcher boundary and invokes the exact private
`/opt/infrascan/bin/subdomain` worker.

Port-aware web crawling likewise invokes the exact private
`/opt/infrascan/bin/portscan` worker rather than recursively entering a public
alias. If that worker cannot produce a reusable report, EmailGrab may fall back
to the validated managed Nmap executable while still running as `aiuser` in the
same results spool. No extra flag is required.

### 2. Basic Usage

```bash
# Run all default tools and features on the original target
# By default, discovered subdomains use web, whois, and webfinder
/usr/bin/emailgrab example.com

# Run without subdomain expansion (normal mode)
/usr/bin/emailgrab example.com --skip-tools subdomains

# Reuse/create domainscan reports and run every enabled email test on subdomains
# --full is accepted before or after the target; these forms are equivalent
/usr/bin/emailgrab --full example.com
/usr/bin/emailgrab example.com --full

# Run all default tools against multiple targets
# Each original target gets its own <target>.emails.txt file
/usr/bin/emailgrab andreabodei.com haxor.ai infrascan.net

# Replace the defaults with a selected subset while retaining expansion
/usr/bin/emailgrab example.com --tools subdomains,web,whois,gpg,webfinder

# Search public GitHub data through the managed collector
/usr/bin/emailgrab example.com --tools github

# Skip optional external wrappers
/usr/bin/emailgrab example.com --skip-tools emailharvester,theharvester

# Route scanner connections through Tor
/usr/bin/emailgrab example.com --tor

# Select one collector without bypassing the dispatcher
/usr/bin/emailgrab https://example.com --tools web
/usr/bin/emailgrab example.com --tools whois
```

#### Automatic email-only output

Every completed EmailGrab run writes a plain-text email list and a JSON report
per original target. The public `emailgrab` command publishes both files from
its private runtime into the launch directory:

```text
website.com.emails.txt
website.com.emails.json
```

For example, both `website.com` and `https://Website.com:8443/contact` write
`website.com.emails.txt`. The file contains only lowercase, sorted,
deduplicated email addresses, one per line. It has no heading, numbering,
counts, source labels, or mail-server data. Results found on subdomains
discovered from the original target are included in that target's file.
The JSON companion contains the same addresses in `emails`, their count in
`unique_emails`, the original `target`, a `generated` timestamp, and per-email
`sources`. Findings harvested from same-target Webscan/Vulnscan reports update
both formats, including counts and source attribution. Internationalized and
punycode email domains are preserved.

When no addresses are found, the TXT file is empty and the JSON report contains
an empty `emails` array and a zero count. Both files are required for a successful
publication; incomplete exports fail without deleting the private results.
Existing reports and concurrent runs are preserved by publishing a complete
run into a separate `emailgrab-run-*` directory, whose path is printed.

Both automatic filenames are reserved: `--output website.com.emails.txt` and
`--output website.com.emails.json` are rejected. For hostnames that normalize
to a leading non-alphanumeric character, such as `::1`, the filename receives
a `target_` prefix to remain compatible with the runtime publisher.

### 3. Crawling HTTP(S) services on every open port

The default `web` collector always retains its normal `https://<target>` and
`http://<target>` starting points, which cover HTTPS on port 443 and HTTP on
port 80. It also discovers web services on nonstandard ports before directory
crawling.

EmailGrab first looks in its private run directory for a valid, content-validated
port-scan JSON or HTML report belonging to the same target. If none is usable,
the managed command also considers matching reports in the directory from which
you launched it, when that directory is readable and searchable by `aiuser`.
It does not follow report-file symlinks or widen directory permissions. A
private report remains authoritative over a caller report; an inaccessible
caller directory triggers fresh discovery.
Both standard `*.portscan.json`/`*.portscan.html` and SA-TCP-INF
`tcp_scan_*.json`/`tcp_scan_*.html` reports can be reused; JSON is preferred
when both formats are present. A valid TCP report is authoritative even when it
contains no open ports, so an empty valid report also suppresses a new port
scan. The default 443 and 80 crawl starting points are still retained in that
case.

When no reusable report is present, EmailGrab invokes the exact private
`/opt/infrascan/bin/portscan` worker with its full TCP profile. It does not
recursively call `/usr/bin/portscan` or bypass the managed component with a
caller-owned Nmap process. Every open TCP port in the result is considered,
not only ports whose reported service name contains `http`. EmailGrab actively
tries both HTTP and HTTPS on each open port, then adds every confirmed HTTP(S)
endpoint to the directory crawl. This includes endpoints such as
`http://example.com:8080` and `https://example.com:8443`. The crawler retries
certificate-validation failures without verification so self-signed/private-CA
HTTPS services can still be inspected. Reports created through
the private Portscan worker remain in the dispatcher-assigned results spool so
later EmailGrab runs for the same target can reuse them. If the worker cannot
produce a usable report, EmailGrab may try the validated managed Nmap
executable while remaining `aiuser` in the same spool. If neither scanner is
available, the crawler still uses its standard HTTPS/443 and HTTP/80 starting
points. Port discovery scans only the common web-facing ports by default
(`EMAILGRAB_WEB_PORT_SCAN`, default `--common`; the Nmap fallback uses
`EMAILGRAB_WEB_PORT_NMAP_SPEC`): a full 1-65535 scan per host, repeated for
every discovered subdomain, could make the phase run for hours. In `--full`
mode the number of discovered subdomains that are rescanned is capped by
`EMAILGRAB_MAX_SUBDOMAIN_TARGETS` (default 50, 0 disables the cap); all
discovered subdomains are still recorded in the report.

An explicit HTTP error explaining that plain HTTP was sent to an HTTPS port
does not create a second, unusable crawl endpoint. Ordinary HTTP errors and
authentication responses still identify a web service.

This discovery is part of the `web` collector, so it also applies when `web` is
selected explicitly:

```bash
/usr/bin/emailgrab example.com --tools web --verbose
```

Endpoint crawling uses **10 concurrent processes** by default. Set
`--endpoint-workers N` (or `EMAILGRAB_ENDPOINT_WORKERS` in the runner's
environment) to adjust the pool; `1` restores serial crawling. `--threads`
continues to control page workers **within each endpoint**, so the default
pool can use up to 30 page workers. Each endpoint retains its own TXT/JSON
results, logs, one retry on failure, and per-attempt `--tool-timeout`.
Completed/total, failed, and running endpoint counts are displayed during
the crawl and saved in the private work directory's
`web_endpoints/status.json`, together with the current crawl target,
`endpoint_percent`, and `scan_percent`. The overall scan percentage advances
within the web collector: discovery earns 10% of that collector's share,
completed endpoints earn 85% proportionally, and merging earns the last 5%.
Retries count once, when the endpoint finishes; terminal failures count as
processed work and remain visible in the failure count. Merging waits for the
pool to finish and deduplicates all endpoint results with source attribution.

```bash
/usr/bin/emailgrab example.com --tools web --endpoint-workers 10 --threads 3
```

### 4. Using domainscan/subdomain when installed

No extra flag is needed in a default run. The default `subdomains` module uses
the exact private `/opt/infrascan/bin/subdomain` worker after EmailGrab's one
dispatcher crossing. It does not recursively call either public alias.

In normal mode, EmailGrab invokes that worker for each original target as
`<scanner> <domain> --output <temporary-file>`. It parses the
scanner's text or JSON output, keeps only proper subdomains of that target,
deduplicates them, and then runs the enabled collectors among `web`, `whois`,
and `webfinder` against those hosts. If the worker is unavailable,
EmailGrab skips expansion without failing the original-target scan.

Use `--full` for comprehensive subdomain testing and persistent reusable
discovery reports.
Original targets are still processed first. The option forces one subdomain
discovery pass even when `subdomains` was omitted from `--tools` or included in
`--skip-tools`.

EmailGrab then checks its assigned results spool for a content-validated domainscan
JSON or TXT report whose internal target matches the original domain. A valid
empty report also skips a new discovery run. If no matching report exists,
the private Subdomain worker writes:

```text
<target>.domains.json
<target>.domains.txt
```

If the private worker is unavailable, subdomain expansion is skipped and the
original-target results are retained.

EmailGrab then runs every enabled email collector on each discovered host—for
example `admin.website.com` and `subdir.website.com`—including mail, all-port
web crawling, Whois, search, GPG, webfinder, GitHub, EmailHarvester, and
TheHarvester when those tools are enabled. With `--full` alone, the normal
default tool set is enabled; explicit `--tools` and `--skip-tools` may narrow
the email collectors, while `--full` itself retains subdomain expansion. All
original-target and discovered-subdomain results are merged and deduplicated
into the normal email-list and report outputs.

```bash
/usr/bin/emailgrab --full website.com
/usr/bin/emailgrab website.com --full
```

Options may appear before or after targets, so both public-command forms above
are equivalent:

```bash
/usr/bin/emailgrab --full website.com
/usr/bin/emailgrab website.com --full
```

`--tools` replaces the default set; it is not additive. Include `subdomains`
and at least one compatible email collector when requesting a focused expanded
scan:

```bash
# Public command with a focused collector set
/usr/bin/emailgrab example.com --tools subdomains,web,whois,webfinder --verbose

# Installed command; "domainscan" is accepted as an alias for "subdomains"
/usr/bin/emailgrab example.com --tools domainscan,web,whois,webfinder --verbose

# Explicitly disable expansion in normal mode even when the scanner is installed
/usr/bin/emailgrab example.com --skip-tools subdomains
```

The aliases `domainscan`, `subdomain`, `domain-scan`, and
`subdomain-discovery` all select EmailGrab's `subdomains` module; they do not
choose a particular executable or pass options to Subdomain Finder's internal
enumeration engines. Production uses the exact private Subdomain worker and
never recursively calls either public alias. EmailGrab uses any parseable
partial output from a failed child and continues. JSON output records the
chosen `subdomain_tool`, discovered hosts,
and follow-up collector scope; use `--verbose` to show the same discovery detail
in human-readable output.

### 5. Testing

```bash
# Run cheap local tests with EmailGrab's own interpreter
sudo -H -u aiuser /home/aiuser/.local/share/vantage/emailgrab/venv/bin/python \
  -m unittest discover -s tests

# Verify the installed environment without starting a target scan
sudo -H -u aiuser /home/aiuser/.local/share/vantage/emailgrab/venv/bin/python -m pip check
```

Installer regression tests also exercise real local HTTP responses, caller
report validation and private-report precedence. The permission integration
cases require root plus the provisioned `aiuser` account; they otherwise skip:

```bash
sudo /usr/bin/python3 -m unittest discover -s tests -p 'test_installer*compat.py' -v
```

These checks stage temporary copies and switch to the existing account for
permission checks. They do not run the installer, install packages or scan a
public target.

## Main Scripts

### Installer Script (`installer.sh`)
- **Purpose**: Reuses EmailGrab's scoped `/home/aiuser/.local/share/vantage/emailgrab/venv` and installs its base dependencies as `aiuser`
- **Features**: Virtual environment creation and dependency installation. With
  `--system-deps`, apt installs the base packages, including `tor` and `torsocks`.
  Post-install verification checks the dependency closure reachable from
  EmailGrab's own requirements and fails only when that owned graph conflicts;
  unrelated applications cannot conflict with this component environment.
- **Documentation**: `scripts/README_setup.md`

### Main Runner Script (`run_enumeration.sh`)

- **Purpose**: Runs the core email finding tools sequentially and merges results
- **Features**: Complete tool orchestration, automatic per-target `<target>.emails.txt` output, one-or-more target inputs, explicit `--tools`/`--skip-tools` selection, source-aware output merging, automatic retry for supported email collectors, compact-by-default output with `--verbose`/`--debug` for full secondary detail
- **HTTP(S) Port Discovery**: The `web` collector keeps HTTPS/443 and HTTP/80 as baseline crawl seeds, reuses a valid same-target Portscan report from the assigned results spool, or invokes `/opt/infrascan/bin/portscan` as a nested private worker; it never re-enters the public alias
- **Subdomain Discovery**: The runner scans each original target first and then invokes `/opt/infrascan/bin/subdomain` as a nested private worker. Normal discovered-host coverage uses the enabled `web`, `whois`, and `webfinder` collectors; `--full` uses the complete enabled set.
- **Mail Server Recon**: Before the email finders run, it resolves the target domain's mail server (MX record) using `dig`, `host`, or `nslookup` (whichever is available), then `nmap`-scans that server's typical email ports — smtp (25), smtps (465), pop3 (110), pop3s (995), imap (143), imaps (993) — plus http (80) and https (443). Only the **open** ports are listed (`nmap --open`; closed/filtered ports are omitted). Results appear in the final report and in every export format. Requires `dig`/`host`/`nslookup` and `nmap`; if a tool is missing the step degrades gracefully (warns and skips).
- **Default Tools**: `subdomains,mail,web,whois,search,gpg,webfinder,github,extra,emailharvester,theharvester`
- **Default Subdomain Tools**: `web,whois,webfinder`; `--full` expands this to every enabled email collector
- **Multiple Targets**: Pass several domains/URLs in one command. Each original target receives an email-only `<target>.emails.txt` containing results from that target and its discovered subdomains. Original targets are searched first with the full selected tool set, discovered subdomains are searched with the subdomain tool subset, final console/explicit-export emails are merged and deduplicated once, and per-target summary counts are always recorded in JSON output and shown in console/TXT only with `--verbose`/`--debug`.
- **GitHub Search**: Searches public GitHub sources for target-domain emails. Caller tokens are stripped by the dispatcher; managed credentials are used when configured, otherwise the collector uses its public web fallback.
- **Search TLS**: Search engine requests verify TLS certificates by default. Use `--insecure` only when you explicitly need to disable certificate verification.
- **Tool Timeout**: Every external tool invocation is bounded by `timeout(1)`. The default is 600 seconds; operators use `--tool-timeout N`, while kill-grace and environment settings are private managed configuration. Caller environment values do not cross the dispatcher.
- **Interruption**: `Ctrl-C` (or `SIGTERM`) stops the run, prints an explicit "results are incomplete" error and exits `130`.
- **Tor Support**: Use `--tor` to route network-capable scanner commands through
  the preinstalled `torproxy` tool and the Tor SOCKS proxy at
  `127.0.0.1:9050`. The runner exits before scanning if `torproxy` is missing.
- **Documentation**: `scripts/README_run_enumeration.md`

### Tor Usage

Install the Tor packages and ensure the service is running before starting a
Tor-routed scan:

```bash
cd /path/to/VAPT
sudo ./installer.sh --only INFO
sudo systemctl enable --now tor
/usr/bin/emailgrab example.com --tor
```

`--tor` applies to the scanner's collectors, external discovery commands, DNS
lookups, and mail-server connection scans. It does not proxy local result
merging or report generation. Tor must expose its SOCKS listener on the default
address `127.0.0.1:9050`, and `torproxy` must be available on `PATH`.

## Private collector components

The `scripts/run_*_checker.sh` and matching Python modules are private EmailGrab
collectors. They require the fixed `aiuser` identity and a dispatcher marker and
must not be used as standalone scan entrypoints. Select collectors with
`/usr/bin/emailgrab --tools ...`; this preserves the sanitized environment,
runtime identity, progress contract, and report ownership.

## Setup Scripts

The following setup helpers are invoked by the installer as `aiuser`; operators
should use the project installer rather than run them directly:
- `setup_emailharvester.sh` - EmailHarvester installation
- `setup_gpg.sh` - GPG tools installation
- `setup_search.sh` - Search tools setup
- `setup_theharvester.sh` - Upstream TheHarvester installation in its dedicated VANTAGE environment
- `setup_whois.sh` - Whois tools setup

## Output and Results

### Generated Files

- **Automatic Email List**: `<normalized-target>.emails.txt`, always written for each original target; email addresses only, one per line, sorted and deduplicated
- **Optional TXT Report**: Written with `--output FILE --format txt`; email-first report with every unique email, then a compact run summary; the compact per-target summary is included only with `--verbose`/`--debug`
- **Optional CSV Output**: Written with `--output FILE --format csv`; one row per unique email with exact source attribution and the target list
- **Optional JSON Output**: Written with `--output FILE --format json`; aggregate counters, `original_targets`, expanded `targets`, `emails`, `discovered_subdomains`, `subdomain_email_tools_run`, `target_summaries`, `email_sources`, and mail server data
- **Log Files**: Per-run tool logs are written in the temporary run directory while the runner is active

### File Locations

- **Automatic Email Lists**: Written to the directory from which EmailGrab is invoked as `<normalized-target>.emails.txt`
- **Explicit Report**: Written to the path supplied with `--output`
- **Logs/Temp**: Transient per-run temp files and tool logs in `/tmp/email_finders_<pid>/` (`run_enumeration.sh` cleans these up on exit)
- **Data**: Test data and configuration files in `data/` directory
- **Reports**: Documentation and reports in `reports/` directory

### Multi-Target Output

When several targets are provided, each original target is scanned independently
with the selected tools first. The runner then runs domainscan/subdomain for the
original targets, scans discovered subdomains with the lighter subdomain tool
scope, and writes one `<normalized-target>.emails.txt` for each original target.
With `--full`, discovered subdomains instead run every enabled email collector.
Each file contains emails found from that original target and subdomains
expanded from it. EmailGrab also performs one final merge across all target/tool
outputs for the console and any explicit TXT/CSV/JSON report. Source
labels in CSV/JSON are prefixed with the target domain, for
example `haxor.ai/GitHub` or `infrascan.net/WebFinder`, so duplicate emails keep
their provenance.

If subdomain discovery is enabled, the `targets` field is the expanded email
scan target list: original targets plus discovered subdomains such as
`www.infrascan.net` or `admin.infrascan.net`. The final `EMAIL ADDRESSES FOUND`
section remains one combined deduplicated list across every original target and
subdomain. By default, original targets use every selected email-discovery tool,
while discovered subdomains use the enabled tools among `web`, `whois`, and
`webfinder`; heavier
tools such as `mail`, `search`, `gpg`, `github`, `emailharvester`, and
`theharvester` stay scoped to the original targets.

### Runtime progress and ownership

Default console output shows the copyright notice, the shared 32-cell progress
bar, then an email-first compact report. The same percentage is written
atomically to `.emailgrab.<uid>.<UTC timestamp>.progress` in the invocation
directory, paired with the same hidden basename ending in `.log`; both are
private mode `0600`. Path precedence is CLI `--progress-file` / `--log-file`,
then `EMAILGRAB_PROGRESS_FILE` / `EMAILGRAB_LOG_FILE`, then generic
`INFRA_PROGRESS_FILE` / `INFRA_LOG_FILE`, then the paired defaults.

`--silent` is EmailGrab's compact default result mode; it does not disable the
native progress bar or either runtime file. An external orchestrator sets
`VAPTSCAN_MANAGED_PROGRESS=1` to suppress only EmailGrab's bar while retaining
the scalar and log. Dynamic subdomains use reserved progress ranges—original collectors
0–45%, subdomain discovery 45–55%, discovered-subdomain collectors 55–95%, and
merge/export 95–100%—so discovering more targets cannot make the percentage
move backward or report completion early. `100` is published only after the
automatic per-original-target TXT/JSON pairs and any requested combined report
have been written successfully; failed, timed-out, or interrupted runs retain
an incomplete value.

Within a web collector, completed endpoints contribute a fractional share of
that collector's phase budget. Percentages retain two decimal places, using
fixed-point arithmetic, and the same value reaches the native bar and private
progress file. A retry never earns a second share. These percentages measure
weighted processing progress, not time remaining or email coverage. With one
original target, the scan percentage covers that target and its subdomains;
when multiple originals are supplied to one invocation, it covers their
combined phase budgets. Independent target invocations each have their own
progress file. See [the calculation plan and examples](memory/progress-calculation.md).

VAPTScan registers one EmailGrab process as one activity. Every collector and
the optional Subdomain process launched inside EmailGrab is owned by that
single producer and must not be registered or averaged again. A standalone
`subdomain` command remains its own producer only when an operator or future
scheduler launches it independently.

The final report prints the complete deduplicated email list first,
then a short summary with target count, source-hit counts, subdomain count,
mail-server count, selected tools, subdomain email-tool scope, and duration.
Detailed secondary sections such as the compact and full per-target summary
tables, full mail-server recon, and discovered subdomain lists are shown only
with `--verbose` or `--debug`. JSON output keeps the full structured detail
(including `target_summaries`) and places `emails` near the top of the document.
Console verbosity never changes the contents of the automatic
`<target>.emails.txt` files.

## Security Considerations

### Legal Notice
This tool suite is intended for authorized security testing only. Users must:
- Obtain proper authorization before searching for email addresses
- Comply with all applicable laws and regulations
- Respect rate limits and usage policies
- Use responsibly and ethically

### Best Practices
- Always obtain proper authorization before use
- Respect tool rate limits and terms of service
- Use appropriate delays between requests
- Follow responsible disclosure practices

## Troubleshooting

### Common Issues
1. **Tool Not Found**: Re-run `sudo ./installer.sh --only INFO` from the VAPT root
2. **Permission Denied**: Verify `/usr/bin/emailgrab`; do not change private runner permissions
3. **Dependency Issues**: Re-run the workspace installer and inspect its `aiuser` dependency check
4. **Network Issues**: Check internet connectivity and firewall settings

### Getting Help
1. Check individual tool documentation in `scripts/` directory
2. Review error messages and logs
3. Verify tool installation and configuration
4. Test with known working domains

## Performance

### Optimization Tips
- Use appropriate timeout values for your network
- Monitor system resources during execution
- Use selected tools or smaller target batches for faster results
- Consider using individual tools for specific needs

### Resource Usage
- **Memory**: 50-500MB depending on tool and target
- **CPU**: Low to moderate usage during execution
- **Network**: Varies based on tool and target
- **Storage**: Minimal, only for output files

## Integration

### Script Integration
```bash
#!/bin/bash
# Example integration script

TARGETS=("example.com" "example.org" "example.net")
OUTPUT_DIR="./results"
OUTPUT_FILE="$OUTPUT_DIR/emailgrab-results.json"

# Run comprehensive email discovery
mkdir -p "$OUTPUT_DIR"
/usr/bin/emailgrab "${TARGETS[@]}" --output "$OUTPUT_FILE" --format json

# Process results
process_email_results "$OUTPUT_DIR"
```

### Automation
```bash
#!/bin/bash
# Automated email discovery

TARGETS=("example.com" "google.com" "github.com")
OUTPUT_DIR="./results"

mkdir -p "$OUTPUT_DIR"
/usr/bin/emailgrab "${TARGETS[@]}" \
    --output "$OUTPUT_DIR/merged-emails.json" \
    --format json
```

## License

This software is provided "as is" without warranty of any kind. Use at your own risk.

**Copyright (c) 2026-2036 Andrea Bodei - info at andreabodei.com - All rights reserved.**

## EmailGrab Python Environment

All EmailGrab Python scripts and general dependencies use
`/home/aiuser/.local/share/vantage/emailgrab/venv`. Use the workspace installer
for dependency maintenance and the component interpreter for a read-only audit:

```bash
sudo /home/spabam/Dropbox/Public/VANTAGE/Security/VAPT/installer.sh --only INFO
sudo -H -u aiuser /home/aiuser/.local/share/vantage/emailgrab/venv/bin/python -m pip check
```

TheHarvester alone remains in the intentional dependency-conflict application
environment at `~aiuser/.local/share/vantage/theharvester/venv`. Its managed
installer and private launcher create, maintain, and invoke it as `aiuser`;
operators do not activate it or run its interpreter or pip directly.

<!-- VANTAGE-PYTHON-ENV-STANDARD:START -->
## VANTAGE Python environment standard

Every managed host-side EmailGrab Python command uses the fixed passwd account
`aiuser` and its component environment at
`/home/aiuser/.local/share/vantage/emailgrab/venv`. It never
uses the caller or root account's `HOME`, an activated environment, a project-local
environment, bare `pip` or `pip3`, or `pip --user`.

From any account, use the workspace installer; it resolves `aiuser` through the
passwd database and switches identity before creating the component environment
or installing a package:

```text
sudo /home/spabam/Dropbox/Public/VANTAGE/Security/VAPT/installer.sh --only INFO
```

Pip is always interpreter-bound (`/home/aiuser/.local/share/vantage/emailgrab/venv/bin/python -m pip`). Managed
project installers and launchers apply the same identity transition automatically.
Before a managed installation starts, its `installer.sh` checks the system passwd
database; if `aiuser` is absent, the canonical privileged runtime helper creates
and validates the account. Help, dry-run, and read-only inspection modes never
create it. Runtime tools never install or repair packages; provision dependencies
first. Any contradictory upstream setup command elsewhere in this file is
reference-only in this integration—use the VANTAGE installer or launcher instead. A container, OS-managed
service, or dependency-incompatible upstream application may use a separate
environment only under `aiuser` (or inside its isolated filesystem) and only
when its component documentation explicitly says so.
<!-- VANTAGE-PYTHON-ENV-STANDARD:END -->
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
