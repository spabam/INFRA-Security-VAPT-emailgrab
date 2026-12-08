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

# Email Finder Installer Script

**Copyright (c) 2026-2036 Andrea Bodei**  
**Email: info@andreabodei.com**

## Overview

The Email Finder Installer Script (`installer.sh`) creates or reuses
`/home/aiuser/.local/share/vantage/emailgrab/venv` and installs the Email Finder Suite's base dependencies
from `data/requirements.txt` as `aiuser`.

This installer covers the core Python dependencies for the web, whois, search,
and default EmailHarvester checkers. Tool-specific components have setup scripts
under `scripts/`. In particular, `setup_theharvester.sh` installs the real
upstream `laramies/theHarvester` project in the intentional dependency-conflict
application environment at `~aiuser/.local/share/vantage/theharvester/venv`.
The managed installer creates, installs into, validates, and invokes that
environment as `aiuser`; callers do not activate or address it directly.

## Runtime progress boundary

This is installation documentation, not an assessment producer. Dependency
download/setup messages do not use the scanner `.progress/.log` contract and
must never enter VAPTScan's percentage. A later `emailgrab` scan owns the
private `.emailgrab.<uid>.<UTC timestamp>.progress/.log` pair, its stdout and
managed-mode behavior, and report-gated 100. Tool setup and nested collectors
do not become separate activities. See [`../README.md`](../README.md).

## Features

- **Scoped EmailGrab Environment**: Creates or reuses `/home/aiuser/.local/share/vantage/emailgrab/venv` as `aiuser`
- **Base Dependency Install**: Installs requirements from `data/requirements.txt`
- **Dependency Audit**: Checks EmailGrab's owned dependency closure during
  post-install verification inside its component environment
- **Simple Setup**: One-command installation

## Prerequisites

- Bash shell
- Python 3.6 or higher
- the VAPT workspace installer for interpreter-bound dependency operations
- Internet connection for downloading dependencies

## Usage

```bash
cd /path/to/VAPT
sudo ./installer.sh --only INFO
```

## Managed setup boundary

The individual `setup_*.sh` files are private installer helpers. They require
the passwd account `aiuser` and must not be used to install into the invoking
account's home. From the VAPT workspace root, run
`sudo ./installer.sh --only INFO` to execute them through the managed
installation path.

For maintenance of EmailGrab's scoped Python dependencies, use:

```bash
sudo /home/spabam/Dropbox/Public/VANTAGE/Security/VAPT/installer.sh --only INFO
```

The workspace installer also creates or verifies the isolated
`~aiuser/.local/share/vantage/theharvester/venv` dependency-conflict exception
and exposes the exact command `/home/aiuser/.local/bin/theHarvester`; all of
those actions dispatch as `aiuser`.

## What It Installs

- **Virtual environment**: `/home/aiuser/.local/share/vantage/emailgrab/venv`, selected by the managed runtime without activation
- **Python packages**: from `data/requirements.txt`

## Troubleshooting

### Python Not Found
```
Error: Python 3.6+ not found
```
**Fix**: Install Python 3.6+ and retry.

### Permission Denied
```
Error: Permission denied
```
**Fix**: Run `sudo ./installer.sh --only INFO` from the VAPT workspace root;
do not change component-helper permissions as a workaround.

### Dependency Installation Failed
```
Error: Failed to install dependencies
```
**Fix**: Check internet connectivity, then rerun `sudo ./installer.sh --only INFO` from the VAPT workspace root.

## Verification

```bash
sudo -H -u aiuser /home/aiuser/.local/share/vantage/emailgrab/venv/bin/python -m pip check
/usr/bin/emailgrab --help
```
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
