<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
# EmailGrab collectors and helpers — architecture

**Folder:** `Security/VAPT/INFO/OSINT/emailgrab/scripts/`

**Authors:** INFRA AI OU (main author), with the help of Haxor AI OU and Yameveo.

The private components of EmailGrab: one Python collector per public source,
their shell launchers, the shared extraction library, the result merger, the
port-aware web-service discovery, the setup helpers run by the installer and
the encrypted-worker wrapper. They require the fixed `aiuser` identity and a
dispatcher marker; operators select collectors with
`/usr/bin/emailgrab --tools ...`, never by running these files.

## Technology

- Python 3 with `requests`, `beautifulsoup4`, `lxml`, `urllib3`,
  `defusedxml` and `EmailHarvester` in EmailGrab's own environment.
- Upstream theHarvester in an isolated application environment.
- GPG keyserver queries, WHOIS, DNS, the GitHub API or web search, search
  engines (Google, DuckDuckGo, Yahoo), crt.sh, security.txt and RDAP.
- Bash launchers and setup scripts; `shc` for the worker.

## Contents

| File | Role |
| --- | --- |
| `emailgrab_common.py` | The single extraction, validation and normalization library: internationalized and punycode domains, exclusion of asset-name and code-host patterns, report helpers |
| `email_checker.py` | Port-aware web collector: crawls HTTPS/443 and HTTP/80 plus web endpoints found by a portscan report |
| `web_service_discovery.py`, `web_endpoint_runner.py` | Finds crawlable HTTP services in SA-SCAN or Nmap reports and runs a bounded pool of endpoint crawlers with isolated outputs |
| `web_email_finder.py`, `whois_email_checker.py`, `search_email_checker.py`, `gpg_email_checker.py`, `github_email_checker.py` | Collectors for web pages, WHOIS, search engines, GPG keyservers and public GitHub code and commits |
| `extra_sources.py` | Passive sources: certificate transparency, security.txt, DNS SOA, RDAP, and an optional adapter that needs a managed credential |
| `emailharvester_checker.py`, `theharvester_checker.py` | Integrations of EmailHarvester and theHarvester |
| `smtp_permutation_checker.py` | Private helper outside the default pipeline: generates role and name-based candidates and, only with `--verify`, tests them over SMTP `RCPT TO` with catch-all detection |
| `subdomain_result_parser.py` | Extracts target-domain subdomains from Subdomain Finder output |
| `email_result_merger.py` | Merges collector outputs with exact validation, de-duplication and source attribution |
| `test_working_tools.py` | Smoke check of the installed collectors |
| `run_*_checker.sh` | Private launchers of the collectors |
| `setup_*.sh`, `setup_runtime.sh` | Installer-run setup of EmailHarvester, GPG tools, search, theHarvester and WHOIS, with a shared fixed-account guard |
| `emailgrab.wrapper` | Private worker `/opt/infrascan/bin/emailgrab`: decrypts the packaged archive and runs `../run_enumeration.sh`. Compiled with `shc` |
| `README_*.md` | Guides for each collector, the runner, setup and the search and WHOIS tools |

## Related documents

- [EmailGrab architecture](../ARCHITECTURE.md): how the runner orchestrates
  these components.
- [Run enumeration guide](README_run_enumeration.md): the runner's options.
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
