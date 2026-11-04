---
name: build-test-workflow
description: How to compile and test the emailgrab OSINT toolkit
metadata:
  type: project
---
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


EmailGrab is an OSINT email-enumeration toolkit with private Python collectors,
shared extraction/report helpers, and the `run_enumeration.sh` orchestrator.

**Compile/install:** from the VAPT root, run
`sudo ./installer.sh --only INFO`. It builds the fixed `aiuser` environment,
installs `data/requirements.txt` as `aiuser`, re-bundles the encrypted runtime,
publishes the private worker, and links `/usr/bin/emailgrab` to the central
dispatcher before post-install verification.

**Test:** from the VAPT root, use
`./python-env.sh python -m unittest discover -s INFO/OSINT/emailgrab/tests -p 'test_*.py' -v`.
Pytest is not required by this suite.

**Output:** every run always writes BOTH `<target>.emails.txt` and `<target>.emails.json` per original target (JSON adds per-email source attribution). Individual tools also write both formats whenever `--output` is given — driven by `common.report_outputs()`. The per-target JSON is built by `email_result_merger.py render-json`.

Scripts import sibling modules by bare name (Python puts the script dir on sys.path[0]), so shared helpers live in `scripts/`. `scripts/emailgrab_common.py` is the single source of truth for email regex/validation/normalization + role-address and name-permutation generation — every collector imports it (do not reintroduce per-file regex).

`extra_sources.py` provides the default `extra` tool (crt.sh, security.txt, DNS
SOA RNAME, and RDAP). Its optional Hunter.io adapter requires a credential in
the managed worker environment; caller credentials are removed by the
dispatcher. `smtp_permutation_checker.py` generates name/role candidates and
has explicit SMTP verification, but has no public dispatcher entry or tool
selector and is not part of the default pipeline. Search runs rotated queries
against Google, DuckDuckGo, and Yahoo; Bing is unsupported and produces a
warning when requested. GitHub also searches commit metadata.
`run_enumeration.sh` uses `set -uo pipefail` (without `-e`, by design) and remains
a private packaged worker. Run scans only through `/usr/bin/emailgrab`.
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
