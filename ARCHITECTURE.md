<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
# EmailGrab — architecture

**Folder:** `Security/VAPT/INFO/OSINT/emailgrab/`

**Authors:** INFRA AI OU (main author), with the help of Haxor AI OU and Yameveo.

EmailGrab is the INFO/OSINT email discovery tool behind the public command
`emailgrab`. For one or more authorized domains it resolves and port-checks
the mail servers, runs a set of public-source collectors, optionally expands
the scan to the target's subdomains, and merges every result into a
de-duplicated, source-attributed address list. It is its own git repository
(with its own `AGENTS.md`), nested in the VAPT suite.

## Role in VANTAGE

- Suite installer component `info.emailgrab`, run by the OSINT aggregator
  after Subdomain Finder, which provides the nested `subdomain` worker; the
  aggregator blocks EmailGrab when Subdomain Finder failed.
- VAPTScan registers one EmailGrab process as one optional activity; every
  collector and the nested subdomain run belong to it.
- Other callers: the `osint` umbrella command, Bruteforce `--full` (email
  enriched credentials), and the MUUUUI Tools page Email Grab through the
  VAPT platform.
- In the VAPT container release it is installed natively in the
  `vapt-osint` image (agent `127.0.0.1:8111`).
- Version: the `emailgrab` entry of `Security/VAPT/VERSION`.

## Technology

- Bash orchestrator `run_enumeration.sh` (`set -uo pipefail`, every external
  tool bounded by `timeout`, 600 seconds by default).
- Python 3 collectors in EmailGrab's own environment
  (`/home/aiuser/.local/share/vantage/emailgrab/venv`) with `requests`,
  `beautifulsoup4`, `lxml`, `urllib3`, `defusedxml` and `EmailHarvester`;
  upstream theHarvester in an isolated application environment.
- DNS tools (`dig`, `host` or `nslookup`) and Nmap for mail-server recon;
  SA-SCAN reports or the private Portscan worker for port-aware crawling.
- Public sources: web pages, WHOIS, Google, DuckDuckGo and Yahoo, GPG
  keyservers, GitHub code and commits, crt.sh, security.txt, DNS SOA, RDAP.
- Tor through `torproxy` (SOCKS at `127.0.0.1:9050`).
- `shc` and encrypted 7-Zip with a SHA-256 manifest for the private runtime.

## Contents

| File | Role |
| --- | --- |
| `run_enumeration.sh` | The orchestrator: target normalization, mail-server recon, collector scheduling with retries, subdomain expansion, merging, per-target outputs and the progress pair |
| `installer.sh` | Component installer: the scoped environment as `aiuser`, optional system packages (`--system-deps`), setup helpers, the encrypted archive `/opt/infrascan/lib/0109684768` with its manifest, the compiled worker and the `/usr/bin/emailgrab` alias; delegates to the `vapt-osint` container on a host with the VAPT container release |
| `README.md` | Component guide: tools included, address recognition, usage, output, progress, Tor, integration |
| `AGENTS.md` | Agent rules of this repository (copyright notice, verbatim BSD licence, mandatory SAST check) |
| `LICENSE` | BSD 3-Clause licence text, kept verbatim |
| `LICENSE.md` | Proprietary software licence text |
| `COPYRIGHT` | Copyright notice for files that cannot carry a comment |
| `.gitignore`, `.sast-suppressions` | Secrets and local databases kept out of git; reviewed SAST false positives |

## Subfolders

| Folder | Summary |
| --- | --- |
| [`scripts/`](scripts/ARCHITECTURE.md) | The private collectors (web, WHOIS, search, GPG, GitHub, extra passive sources, EmailHarvester, theHarvester), the shared extraction library, port-aware web-service discovery and endpoint crawler pool, the merger, setup helpers and the `shc`-compiled worker wrapper. |
| [`tests/`](tests/ARCHITECTURE.md) | `unittest` regressions of collectors, address recognition, progress budgets, report reuse, runtime identity, endpoint scheduling and installer compatibility. |
| [`data/`](data/ARCHITECTURE.md) | `requirements.txt` of the EmailGrab environment and a few sample outputs of early collector runs. |
| [`memory/`](memory/ARCHITECTURE.md) | Maintainer notes on the build and test workflow and on the progress calculation that the README links. |
| `reports/` | Integration and test reports of earlier development rounds and a README on the runtime artifact boundary. No ARCHITECTURE.md: records. |
| `email_socials_validator/` | Empty placeholder for a future social-profile validator; no files. |

## How it works

1. `/usr/bin/emailgrab` enters the VAPT frontend. The dispatcher crosses to
   `aiuser` once and runs `/opt/infrascan/bin/emailgrab`, which verifies and
   decrypts the archive and runs `run_enumeration.sh` in the run spool.
2. The runner resolves each target's MX host and lists its open mail and web
   ports with Nmap (`--open`).
3. The selected collectors (default: subdomains, mail, web, whois, search,
   gpg, webfinder, github, extra, emailharvester, theharvester) run on every
   original target. The web collector keeps HTTPS/443 and HTTP/80 and adds the
   web endpoints of a reusable portscan report or of the private Portscan
   worker.
4. The private Subdomain Finder worker discovers subdomains; they are scanned
   with the `web`, `whois` and `webfinder` collectors, or with every enabled
   collector under `--full`.
5. Outputs are merged with source attribution. Each original target gets
   `<target>.emails.txt` and `<target>.emails.json`, which the frontend
   publishes into the caller's directory; `--output` adds TXT, CSV or JSON
   reports.

Progress uses reserved ranges (original collectors 0-45%, subdomain discovery
45-55%, discovered-subdomain collectors 55-95%, merge and export 95-100%), so
it never moves backwards; 100 follows the written outputs. `Ctrl-C` ends the
run with exit status 130 and an explicit incomplete-results message.

## Security model

- Every collector requires the fixed `aiuser` identity and a dispatcher
  marker; scans run only through `/usr/bin/emailgrab`.
- Caller credentials are removed by the dispatcher; the GitHub API and the
  optional extra source use managed credentials when configured.
- Search requests verify TLS unless `--insecure` is given.
- The SMTP permutation helper is outside the default pipeline and has no
  public selector; its candidates are not discovered or verified mailboxes.

## Related documents

- [README](README.md): usage, outputs, progress and troubleshooting.
- [Run enumeration guide](scripts/README_run_enumeration.md): every runner
  option.
- [Progress calculation](memory/progress-calculation.md): the progress plan.
- [AGENTS](AGENTS.md): rules for changes in this repository.
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
