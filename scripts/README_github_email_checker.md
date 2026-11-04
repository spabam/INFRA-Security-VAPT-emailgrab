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

# GitHub Email Checker

**Copyright (c) 2026-2036 Andrea Bodei**

## Overview

`github_email_checker.py` searches public GitHub-hosted source code and commit
metadata for email addresses belonging to a target domain. It extracts author
and committer addresses and addresses in commit messages. It is included in the default
`run_enumeration.sh` workflow and its results are merged into the final
deduplicated email list with `GitHub` source attribution.

## Runtime progress ownership

`github_email_checker.py` is a nested EmailGrab collector, not an independently
aggregated scanner. EmailGrab includes its work in one `emailgrab` activity and
owns the private `.emailgrab.<uid>.<UTC timestamp>.progress/.log` pair. The
parent's CLI/tool/generic overrides, stdout and managed-mode behavior, and
report-gated 100 apply. `--verbose` here controls collector detail; it does not
create suite progress. See [`../README.md`](../README.md).

## Behavior

- Matches emails for the exact target domain and subdomains.
- Ignores unrelated domains found in the same files or search pages.
- Uses GitHub API code search only through a reviewed managed credential
  channel.
- Falls back to public GitHub web search when no managed credential is
  available.
- Writes plain email lines for TXT output so the main merger can parse them
  reliably.

## Usage

```bash
/usr/bin/emailgrab example.com --tools github --output github_emails.txt
```

With collector diagnostics enabled:

```bash
/usr/bin/emailgrab example.com --tools github --verbose
```

The dispatcher deliberately does not inherit caller credentials such as
`GITHUB_TOKEN`. The managed command therefore uses the collector's public
fallback unless an administrator adds a separate, reviewed credential channel.

Through the main runner:

```bash
/usr/bin/emailgrab example.com --tools github
```

For multiple targets:

```bash
/usr/bin/emailgrab example.com example.org --tools github
```

The private checker accepts one domain at a time. Multi-target runs are
handled by the EmailGrab worker, which invokes the checker once per target and
merges the final results with target-prefixed source labels such as
`example.com/GitHub`.

## Options

The following options and defaults describe the private Python collector.
The public `emailgrab` command accepts the orchestrator options documented in
[the runner guide](README_run_enumeration.md) and constructs collector
arguments itself. In particular, public `--tool-timeout` bounds the entire
collector (600 seconds by default); it does not set the private request or
subprocess `--timeout`. Collector output is merged into the automatic
per-target TXT/JSON reports and any requested combined report.

| Option | Description | Default |
|--------|-------------|---------|
| `domain` | Target domain to search | required |
| `--output`, `-o` | Output file path | stdout summary only |
| `--format` | Output format: txt, csv, json | txt |
| `--timeout` | Request timeout in seconds | 15 |
| `--max-results` | Maximum API code results to scan | 50 |
| `--verbose`, `-v` | Print detailed progress | False |
| `--banner` | Show banner and exit | - |

## Notes

GitHub API code search is rate-limited and generally requires authentication.
Without a token, public web search is attempted but may return fewer results.
Use only for domains and repositories you are authorized to assess.
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
