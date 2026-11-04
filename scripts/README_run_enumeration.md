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

# EmailGrab

**Copyright (c) 2026-2036 Andrea Bodei**  
**Email: info@andreabodei.com**

## Overview

`run_enumeration.sh` is EmailGrab's private packaged worker. Operators enter
through `/usr/bin/emailgrab`; the central dispatcher changes to `aiuser` once,
then the worker runs every enabled email capability against each original
target, performs nested subdomain discovery, scans discovered hosts with the
selected lighter subset, and merges sources into one deduplicated list.

## Runtime progress contract

The public identity is `emailgrab`. Each run creates private (`0600`) paired
files in the dispatcher-assigned `aiuser` spool:
`.emailgrab.<uid>.<UTC timestamp>.progress` and the timestamp-matched `.log`.
The scalar is atomic and monotonic; native stdout uses the shared 32-cell
`Progress: [####----------------------------]  12.5%` form. Path precedence is
validated CLI `--progress-file` / `--log-file`, then dispatcher-managed child
paths and defaults. Caller environment values do not cross the dispatcher.

`--silent` selects compact result output but does not suppress the progress
bar. `VAPTSCAN_MANAGED_PROGRESS=1` suppresses only native progress lines while
the pair continues updating. Reserved ranges cover original collectors (0–45),
Subdomain discovery (45–55), expanded-target collectors (55–95), and final
merge/export (95–100). A clean 100 is written only after automatic per-target
TXT/JSON and requested combined reports succeed.

Web collectors contribute fractional progress while crawling. Their existing
share is split into discovery (10%), endpoint processing (85%), and merging
(5%). Completed endpoints, including failures after their final retry, earn
the endpoint portion proportionally; retries never count as extra endpoints.
The bar and scalar retain two decimal places. Counts, the current crawl
target, endpoint percentage, and the latest scan percentage are also saved in
the private `web_endpoints/status.json` snapshot. This is processed-work
progress, not an estimate of elapsed or remaining time. Details and examples
are in [the calculation plan](../memory/progress-calculation.md).

EmailGrab is one VAPTScan activity. All collector scripts and the optional
nested Subdomain process belong to it and must not be registered separately.
See [`../README.md`](../README.md) and
[`RUNTIME_PROGRESS.md`](../../../../RUNTIME_PROGRESS.md).

## Features

- **Mail Server Recon**: Resolves the target's MX (mail server) record and port-scans its email/web ports
- **Port-Aware Web Crawling**: Keeps HTTPS/443 and HTTP/80 as baseline seeds, discovers HTTP(S) endpoints on every open TCP port, and crawls confirmed nonstandard-port services
- **Subdomain Discovery**: After original-target email discovery, expands
  targets through the installed private Subdomain worker without re-entering a
  public dispatcher alias
- **Tool Orchestration**: Runs multiple discovery tools in sequence
- **Multiple Targets**: Accepts one or more targets and merges all discovered emails once
- **Tool Selection**: Use `--tools` or `--skip-tools` to choose exact modules
- **Output Merging**: Deduplicates, sorts, and preserves source attribution
- **Multiple Output Formats**: TXT, CSV, JSON
- **Email-First Summary**: Final human output starts with the complete email list, then compact secondary counts
- **Compact Default Mode**: Shows copyright, progress bar, then email-first compact results
- **Auto-Retry**: Re-runs supported email collectors once if they exit with a non-zero code; external subdomain discovery runs once
- **Bounded Tools**: Every external tool invocation runs under `timeout(1)` (600s by default), so a network tarpit can no longer stall a run indefinitely; a tool that hits the limit is reported as a failure, never as a run with zero results
- **Secure Search Requests**: Search engine requests verify TLS by default; `--insecure` is explicit opt-in
- **GitHub Code and Commit Search**: Extracts target-domain addresses from code,
  author/committer metadata, and commit messages; code search uses managed
  credentials when configured and otherwise the public web fallback
- **Extra Passive Sources**: The default `extra` collector queries crt.sh,
  security.txt, DNS SOA, and RDAP; its optional Hunter.io adapter requires
  credentials in the managed worker environment, not the caller's shell

## Prerequisites

- The scoped `/home/aiuser/.local/share/vantage/emailgrab/venv`, created or
  reused by the managed workspace installer;
  no activation is needed
- Subdomain Finder installed as the nested private `/opt/infrascan/bin/subdomain` worker
- Portscan installed as the nested private `/opt/infrascan/bin/portscan` worker for discovering additional HTTP(S) crawl endpoints
- For mail server recon: a DNS resolver (`dig`, `host`, or `nslookup`) and `nmap`
  - The step degrades gracefully if these are missing (it warns and skips).
- Tool-specific setup helpers are invoked by the installer as `aiuser`; do not
  invoke the `scripts/setup_*.sh` files to install into the caller's account.

TheHarvester is an intentional dependency-conflict exception. Its managed
helper installs upstream `laramies/theHarvester` in
`~aiuser/.local/share/vantage/theharvester/venv` and exposes the exact
case-sensitive private command as `/home/aiuser/.local/bin/theHarvester`. The
workspace installer and private collector launcher perform its installation
and actions as `aiuser`; callers do not activate or invoke that environment
directly.

## Usage

```bash
/usr/bin/emailgrab <target> [target ...] [options]
```

## Arguments

| Argument | Description |
|----------|-------------|
| `target` | One or more domains or URLs to enumerate. Options may appear before or after targets. |

## Command Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `--output`, `-o` | Additional formatted report path; automatic email-only files are always written | none |
| `--format` | Output format: txt, csv, json | txt |
| `--max-depth` | Max crawl depth (web checker) | 3 |
| `--max-pages` | Max pages to crawl (web checker) | 20 |
| `--threads` | Page crawler threads within each endpoint | 3 |
| `--endpoint-workers` | Concurrent endpoint crawlers (`EMAILGRAB_ENDPOINT_WORKERS` in the runner environment); `1` restores serial crawling | 10 |
| `--delay` | Delay between requests (seconds) | 1.0 |
| `--tool-timeout` | Wall-clock limit for each external tool invocation, in seconds (`0` disables; `EMAILGRAB_TOOL_TIMEOUT`) | 600 |
| `--engines` | Search engines (comma-separated); only `google`, `duckduckgo` and `yahoo` are implemented, any other name is warned about and skipped | google,duckduckgo,yahoo |
| `--tools` | Replace the defaults with tools to run on original targets: `subdomains,mail,web,whois,search,gpg,webfinder,github,extra,emailharvester,theharvester` | all |
| `--skip-tools` | Tools to skip from the selected/default set | none |
| `--full` | Reuse/create domainscan reports and run every enabled email collector on discovered subdomains | False |
| `--insecure` | Disable TLS certificate verification for search engine requests | False |
| `--tor` | Route scanner connections, including domainscan/subdomain, through `torproxy` at `127.0.0.1:9050` | False |
| `--verbose`, `-v` | Verbose output (disables silent mode) | False |
| `--debug` | Debug output (disables silent mode) | False |
| `--silent` | Compact default output: copyright, progress bar, then results | True |
| `--banner` | Show banner and exit | - |
| `--help`, `-h` | Show help | - |

## Examples

### Basic Email Discovery

```bash
/usr/bin/emailgrab https://example.com
```

This creates `example.com.emails.txt` in the dispatcher-assigned `aiuser`
results spool. The file
contains only sorted, deduplicated email addresses, one per line.

### Multiple Targets

```bash
/usr/bin/emailgrab andreabodei.com haxor.ai infrascan.net
```

Original targets are searched independently with the full selected tool set.
When the `subdomains` tool is enabled, EmailGrab then expands each original
target with discovered subdomains. Discovered subdomains are searched with the
enabled tools among `web`, `whois`, and `webfinder`. The final email list is
merged and deduplicated across all targets and subdomains, while summary counts
remain visible per scan target.

Each original target also gets its own `<normalized-target>.emails.txt`. That
file includes emails found on the original target and on subdomains expanded
from it. The console and any explicit report retain their combined view.

### Disable Subdomain Expansion
```bash
/usr/bin/emailgrab example.com --skip-tools subdomains
```

### Full Subdomain Email Discovery

```bash
/usr/bin/emailgrab website.com --full
```

Original targets run first. EmailGrab then reuses or creates a persistent
domainscan JSON/TXT report and runs the complete enabled email tool set on each
discovered hostname, such as `admin.website.com` and `subdir.website.com`.

### Multiple Targets With JSON Output
```bash
/usr/bin/emailgrab andreabodei.com haxor.ai infrascan.net \
  --output results/emailgrab-targets.json \
  --format json
```

### CSV Output
```bash
/usr/bin/emailgrab example.com --output results.csv --format csv
```

### Limit Crawl Depth
```bash
/usr/bin/emailgrab example.com --max-depth 2 --max-pages 10
```

### Select Tools Explicitly
```bash
/usr/bin/emailgrab example.com --tools subdomains,web,whois,gpg,webfinder
```

Outside `--full`, `--tools` replaces the defaults. Omitting `subdomains` from
that list disables subdomain discovery even when `/usr/bin/domainscan` is
installed. `--full` always retains one domainscan expansion pass while still
allowing `--tools` and `--skip-tools` to narrow the email collectors.

### Search GitHub Code Only
```bash
/usr/bin/emailgrab example.com --tools github
```

### Skip Optional External Wrappers
```bash
/usr/bin/emailgrab example.com --skip-tools emailharvester,theharvester
```

### Disable Search TLS Verification Explicitly
```bash
/usr/bin/emailgrab example.com --insecure
```

### Compact Mode (Default)
```bash
/usr/bin/emailgrab example.com --silent
```

### Verbose/Debug Mode
```bash
/usr/bin/emailgrab example.com --verbose
/usr/bin/emailgrab example.com --debug
```

## Tool Execution Order

1. **Original Target Email Discovery** - Runs the selected email tools against each original target
2. **Subdomain Discovery** - Expands original targets through the exact private `/opt/infrascan/bin/subdomain` worker
3. **Subdomain Email Discovery** - Runs the enabled tools among `web`, `whois`, and `webfinder` against each discovered subdomain, or every enabled email collector with `--full`
4. **Final Merge** - Emits one sorted, unique email list with source attribution

For each original target, the selected email tool order is:

1. **Mail Server Recon** - Resolves the MX record and scans email/web ports (see below)
2. **Web Email Checker** - Crawls websites for email addresses
3. **Whois Email Checker** - Extracts emails from whois data
4. **Search Engine Email Checker** - Searches Google, DuckDuckGo, Yahoo
5. **GPG/PGP Email Checker** - Searches GPG key servers
6. **Web Email Finder** - Scrapes common pages and common email patterns
7. **GitHub Email Checker** - Searches public GitHub code for target-domain emails
8. **EmailHarvester Checker** - Uses EmailHarvester
9. **TheHarvester Checker** - Uses TheHarvester

The default `--tools` value is:

```text
subdomains,mail,web,whois,search,gpg,webfinder,github,extra,emailharvester,theharvester
```

That full set applies to original targets. Discovered subdomains run the
selected intersection with this default subset:

```text
web,whois,webfinder
```

## HTTP(S) Service Discovery and Directory Crawling

Whenever the `web` collector runs, EmailGrab keeps the two conventional crawl
seeds for the target:

```text
https://<target>   (port 443)
http://<target>    (port 80)
```

It then looks for additional HTTP(S) services on nonstandard ports. Before
starting a new scan, EmailGrab checks the directory from which the command was
launched for a content-validated portscan JSON or HTML report belonging to the
same target. Standard `*.portscan.*` and timestamped SA-TCP-INF `tcp_scan_*`
reports are supported. JSON is preferred when both versions exist. A valid TCP
report with no open ports is still reusable: it skips the new scan while the
standard HTTPS/443 and HTTP/80 crawl seeds remain enabled.

If no valid same-target report is available, scanner selection is automatic:

1. Reuse a validated same-target Portscan report from the assigned results
   spool when available.
2. Otherwise invoke the exact private `/opt/infrascan/bin/portscan` worker with
   its full TCP profile; EmailGrab does not re-enter `/usr/bin/portscan`.
3. If that worker does not produce a usable report, try the validated managed
   Nmap executable in the same `aiuser` process and results spool. If neither
   scanner is available, continue with the standard 443 and 80 seeds.

EmailGrab collects every open TCP port from the selected report or scan. It
does not trust the scanner's service label to decide whether a port is a web
service. Instead, it actively probes both HTTP and HTTPS on every open port and
crawls every endpoint that responds as HTTP(S). Consequently, services such as
`http://example.com:8080`, `https://example.com:8443`, or web applications on
ports with an unexpected scanner label are included in the same directory and
email crawl. If TLS certificate validation fails, the crawler retries that host
without verification so private-CA and self-signed HTTPS services remain
crawlable.

Confirmed endpoints are crawled in a bounded pool, with 10 processes by default.
Use `--endpoint-workers N` to change that limit. `--threads` applies within
each endpoint, so 10 endpoint workers with 3 page threads allow up to 30 page
workers. Each endpoint has separate TXT/JSON results and logs, one retry on
failure, and its own tool timeout. The next endpoint starts as soon as a slot
is free. Completed, failed, and running counts are displayed during crawling
and recorded in the private `web_endpoints/status.json` file. Final merging
waits for the pool to finish and keeps source attribution and deduplication.

When EmailGrab invokes the private Portscan worker, its generated JSON/HTML
reports are left in the assigned results spool rather than removed with EmailGrab's temporary
files. A later run in that spool can reuse the valid same-target report
and avoid repeating the port scan. Port discovery is attached to the `web`
collector, including `web` runs against subdomains discovered through
`domainscan`/`subdomain`.

A new 1-65535 scan can take substantially longer than reusing an existing
same-target report.

## Subdomain Discovery

Subdomain Finder is a separately installed INFO component. Once EmailGrab has
crossed the dispatcher, its worker uses the exact private
`/opt/infrascan/bin/subdomain` child; it never recursively invokes the public
`/usr/bin/domainscan` or `/usr/bin/subdomain` aliases.

After all original targets have been searched for emails, normal mode calls the
private worker once for each original target using this interface:

```text
/opt/infrascan/bin/subdomain <domain> --output <temporary-file>
```

EmailGrab parses the saved text/JSON output, or captured command
output when that file is empty. It supports `unique_subdomains` and
`results_by_tool` report shapes from Subdomain Finder, keeps only proper
subdomains of the original target (not the apex or unrelated domains),
deduplicates and sorts them, and adds them to the email scan target list. For
example, the email scan target list for `infrascan.net` may become:

```text
infrascan.net
www.infrascan.net
admin.infrascan.net
```

If the private worker is unavailable, subdomain discovery is skipped and the
original targets are scanned normally. Outside `--full`, use `--skip-tools
subdomains` to disable this feature. Any parseable partial output from a
non-zero child result is retained and the overall EmailGrab run continues.

No extra option is required for a default EmailGrab run because `subdomains` is
selected by default. For a focused run, include the discovery module and at
least one compatible email collector explicitly:

```bash
/usr/bin/emailgrab example.com --tools subdomains,web,whois,webfinder
/usr/bin/emailgrab example.com --tools domainscan,web,whois,webfinder
```

`domainscan` and `subdomain` are aliases for the EmailGrab module name
`subdomains`; they do not force a specific executable. EmailGrab does not
forward Subdomain Finder-specific options such as its internal `--tools` list.

### `--full` report reuse and comprehensive subdomain scope

With `--full`, EmailGrab still scans every original target before any discovered
subdomain. At the discovery stage it first searches only the assigned results spool
for content-validated domainscan reports. JSON must contain a matching
top-level `domain` plus domainscan result fields; TXT must begin with the exact
`# Subdomain Enumeration Results for <target>` header. Filenames alone are
never trusted, and a valid matching report with zero subdomains still suppresses
a new discovery run.

When no valid report exists, the private Subdomain worker creates two reusable
files in the assigned results spool:

```text
<target>.domains.json
<target>.domains.txt
```

If the private child is unavailable, EmailGrab keeps the original-target
results and skips expansion.

Each valid discovered hostname is then processed with every enabled email
collector, rather than only the normal lightweight subset. A standalone
`--full` run therefore uses mail, web, Whois, search, GPG, webfinder, GitHub,
EmailHarvester, and TheHarvester on hosts such as `admin.website.com` and
`subdir.website.com`. Explicit `--tools` and `--skip-tools` selections can
narrow those email collectors; `--full` continues to imply the domainscan
expansion pass.

Outside `--full`, discovered subdomains are intentionally scoped to the enabled,
cheaper website and whois collectors: `web` (`scripts/email_checker.py`), `whois`
(`scripts/whois_email_checker.py`), and `webfinder`
(`scripts/web_email_finder.py`). If an explicit `--tools` list omits any of
these three, the omitted collector does not run on discovered hosts. Heavier or
broader tools such as `mail`, `search`, `gpg`, `github`, `emailharvester`, and
`theharvester` run only on the original target domains by default.

## Multi-Target Behavior

For multiple targets or subdomain-expanded runs, each scan target gets its own
temporary workspace. Original targets run the selected email tools once per
target before subdomain discovery starts. Discovered subdomains then run the
enabled tools among `web`, `whois`, and `webfinder`, or every enabled email
collector when `--full` is active. After all target runs finish, the runner
performs a final source-aware merge into one sorted,
deduplicated email list.

Source names are target-prefixed in the final source map when more than one
target is used. Examples:

```text
andreabodei.com/Search
haxor.ai/GitHub
infrascan.net/WebFinder
```

The console and TXT output are email-first: the combined deduplicated email list,
then a compact run summary. The per-target summary table and the discovered
subdomain list are shown only with `--verbose`/`--debug`. JSON output always
includes aggregate fields, `original_targets`, expanded `targets`,
`discovered_subdomains`, `subdomain_email_tools_run`, and a `target_summaries`
array.

## GitHub Email Checker

The `github` tool searches public GitHub-hosted source code and commit metadata
(author/committer addresses and commit messages) for emails matching
the target domain or its subdomains. It only adds addresses such as
`user@example.com` or `user@team.example.com` when the target is `example.com`;
unrelated domains are ignored.

Caller tokens are removed by the public dispatcher. When a managed GitHub
credential is configured, the worker can use API code search; otherwise it
falls back to public GitHub web search, which is usually less complete.

## Mail Server Recon

Before the email finders run, the script identifies and probes the domain's mail
infrastructure:

1. **Resolve the mail server** — extracts the domain from the target and queries
   its **MX records** using the first available resolver, in preference order:
   `dig` → `host` → `nslookup`. Each mail server hostname is then resolved to its
   IPv4 address.
2. **Scan the ports** — for each mail server found, runs
   `nmap -Pn -sT --open -p <ports> <host>` against the typical email ports plus the
   web ports:

   | Port | Service | Port | Service |
   |------|---------|------|---------|
   | 25   | smtp    | 143  | imap    |
   | 465  | smtps   | 993  | imaps   |
   | 110  | pop3    | 80   | http    |
   | 995  | pop3s   | 443  | https   |

   `-sT` (TCP connect) runs without root privileges; `-Pn` skips host discovery so
   hosts that block ping are still scanned; `--open` reports open ports only. The
   report includes the DNS resolver used, the scanned port list, and then only
   open port rows under an `Open ports:` heading. Closed and filtered ports and
   the nmap header are omitted. If none of the scanned ports are open,
   `(no open ports)` is shown.

The default human report shows only the mail-server count. Full mail recon
details — hostname, resolved IP, and the list of open ports — are shown in
console/TXT output when `--verbose` or `--debug` is used, and are included in JSON
as the `mail_servers` array. A `Mail Servers Found` counter is always added to
the summary statistics. Example:

```text
Mail Server Recon for: github.com
DNS resolver used: dig
Ports scanned: smtp(25), smtps(465), pop3(110), pop3s(995), imap(143), imaps(993), http(80), https(443)

----------------------------------------
Mail server: github-com.mail.protection.outlook.com
Resolved IP: 52.101.9.24
Open ports:
25/tcp open  smtp
```

**Graceful degradation:** if no resolver is installed the step is skipped with a
warning; if `nmap` is missing the mail servers and IPs are still listed but the
port scan is skipped; if the domain has no MX records this is reported.

## Output

- **Console Output**: Email-first compact report: final combined email list and short run summary; the compact per-target summary appears only with `--verbose`/`--debug`
- **Automatic Email-Only Output**: One `<normalized-target>.emails.txt` per original target in the assigned results spool, always written; sorted and deduplicated addresses only, one per line, or an empty file when no addresses are found
- **Additional File Output**: Written when `--output` is specified; the automatic email-list filename is reserved and cannot also be used for the formatted report
- **CSV Output**: Email, exact source list, and target list with proper CSV quoting. In multi-target runs, source labels include `target/source`.
- **TXT Output**: Same email-first compact report as console; full secondary sections are included only when the run uses `--verbose` or `--debug`
- **JSON Output**: Includes `original_targets`, expanded `targets`, `emails`, `discovered_subdomains`, `subdomain_email_tools_run`, `target_summaries`, and `email_sources` source attribution
- **Per-Run Temp/Logs**: Stored in `/tmp/email_finders_<pid>/`

## Notes

- Compact mode is the default: copyright notice, progress bar, then email-first results. See [Runtime progress contract](#runtime-progress-contract) for artifact paths, suppression, weighting, and ownership.
- Automatic `<target>.emails.txt` contents are unaffected by compact, verbose, or debug output modes.
- Use `--verbose` or `--debug` to see detailed status output plus secondary sections such as discovered subdomain lists, detailed target tables, and full mail recon.
- Subdomain discovery is part of the default run. It happens after original
  target email discovery and uses the installed private Subdomain worker so the
  nested child remains under the same `aiuser` transition and run spool.
  Discovered subdomains run the enabled tools among `web`, `whois`, and
  `webfinder`.
- The GitHub checker is part of the default run. Caller API tokens are removed
  by the dispatcher; production uses managed credentials when configured and
  otherwise the public web fallback.
- Every external tool invocation is bounded by `timeout(1)`. Tune it with the
  public `--tool-timeout N` option. Other timeout and kill-grace settings are
  private managed configuration; caller environment values do not cross the
  dispatcher. A tool killed on the limit is reported as failed and any
  salvaged results are labelled partial.
- `Ctrl-C` or `SIGTERM` stops the run with an explicit "results are incomplete" error and exit code `130`.
- Some sources require managed credentials or additional installer support;
  rerun the workspace installer rather than invoking setup helpers directly.
- Run `sudo -H -u aiuser /home/aiuser/.local/share/vantage/emailgrab/venv/bin/python -m unittest discover -s INFO/OSINT/emailgrab/tests` for cheap local tests that avoid live external targets.
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
