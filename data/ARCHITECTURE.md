<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
# EmailGrab data — architecture

**Folder:** `Security/VAPT/INFO/OSINT/emailgrab/data/`

**Authors:** INFRA AI OU (main author), with the help of Haxor AI OU and Yameveo.

The dependency list of EmailGrab and a few sample outputs of early collector
runs. Only `requirements.txt` is read by code; the installer packs it into the
runtime archive and leaves the sample outputs out.

## Contents

| File | Role |
| --- | --- |
| `requirements.txt` | Python dependencies installed as `aiuser` into EmailGrab's environment: `requests`, `beautifulsoup4`, `urllib3`, `lxml`, `defusedxml` and a pinned `EmailHarvester` |
| `final_test.json`, `ietf_test.json` | Sample JSON outputs of early test runs (domains, addresses, statistics) |
| `httpbin_emails.csv`, `httpbin_test.csv`, `whois_test.csv` | Sample CSV outputs of early collector runs |
| `ietf_emails.txt`, `whois_emails.txt` | Sample plain address lists of early collector runs |

The sample outputs are records of past runs against public sites and are not
inputs of any test or collector.

## Related documents

- [EmailGrab architecture](../ARCHITECTURE.md): the installer that reads
  `requirements.txt`.
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
