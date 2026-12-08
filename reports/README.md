<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
# EmailGrab Reports

This directory contains report-format notes and preserved development evidence
for EmailGrab. It is not an additional scanner or progress producer.

## Summary

This directory documents EmailGrab's generated report evidence, current public
operator interface, installation checks, collector ownership, and single
top-level progress activity.

## Topics

- [Runtime artifact boundary](#runtime-artifact-boundary)
- [Current operator interface](#current-operator-interface)
- [Installation and verification](#installation-and-verification)
- [Report content](#report-content)
- [Collector relationship](#collector-relationship)
- [VANTAGE Python environment standard](#vantage-python-environment-standard)

## Runtime artifact boundary

A public `/usr/bin/emailgrab` invocation owns one private mode-`0600` pair in
its dispatcher-assigned `aiuser` spool:
`.emailgrab.<uid>.<UTC timestamp>.progress` and the matching `.log`.
Validated `--progress-file` and `--log-file` arguments may relocate the pair.
`--silent` selects compact results and retains native progress;
`VAPTSCAN_MANAGED_PROGRESS=1` suppresses the native bar while retaining file
updates. Progress reaches 100 only after automatic TXT/JSON output and
every requested combined report have been verified.

All collectors, including a nested Subdomain run, belong to that one EmailGrab
activity. Collector files and counters are not independent VAPTScan sources and
must not be added to the aggregate denominator. See
[`../README.md`](../README.md) for the current CLI and
[`RUNTIME_PROGRESS.md`](../../../../RUNTIME_PROGRESS.md) for the suite contract.

## Current operator interface

Use only the installed public command:

```bash
/usr/bin/emailgrab example.com
/usr/bin/emailgrab --full example.com
/usr/bin/emailgrab example.com --tools web,whois,search
/usr/bin/emailgrab example.com --format json --output engagement-emailgrab.json
```

`run_enumeration.sh`, collector launchers, and Python files under `scripts/`
are private packaged workers. Historical examples elsewhere in this reports
tree may show those old development entrypoints; they are retained as evidence
and are not current instructions.

## Installation and verification

Install from the VAPT workspace root:

```bash
sudo ./installer.sh --only INFO
```

The installer creates and owns EmailGrab's component environment as the fixed
account:

```text
/home/aiuser/.local/share/vantage/emailgrab/venv
```

It installs pip requirements as `aiuser`, publishes the private worker, and
links `/usr/bin/emailgrab` to the central dispatcher. Do not create a
caller-home venv or install requirements manually. TheHarvester is the only
EmailGrab-related exception: its conflicting upstream dependencies remain in
`~aiuser/.local/share/vantage/theharvester/venv`, which the workspace installer
creates, installs into, validates, and invokes as `aiuser`. Administrators may
perform a read-only component-environment check explicitly as `aiuser`:

```bash
sudo -H -u aiuser /home/aiuser/.local/share/vantage/emailgrab/venv/bin/python -m pip check
```

## Report content

Depending on selected options, EmailGrab emits a deduplicated email list and a
structured report containing:

- the original authorized targets;
- enabled collectors and source attribution;
- discovered email addresses;
- optional subdomain expansion results;
- collector success, skip, and failure information; and
- timing and summary metadata.

Supported combined formats include text, CSV, and JSON. Explicit output paths
are resolved and validated by the dispatcher before the private worker runs.
Default artifacts remain in the protected `aiuser` results spool.

## Collector relationship

The maintained workflow can combine web crawling, Whois/RDAP, search sources,
GPG key servers, GitHub metadata, mail-oriented checks, EmailHarvester,
TheHarvester, and other configured sources. A collector may produce temporary
diagnostics while a scan is active, but only the EmailGrab parent owns the
public report and progress lifecycle.

Reports may contain personal data, target topology, API-source metadata, and
assessment context. Restrict access and follow the engagement's collection,
retention, and deletion rules.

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
