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

# EmailGrab working-tool diagnostics

`test_working_tools.py` is an internal development diagnostic, not a supported
scanner entrypoint and not a VAPTScan activity. It may contact live services,
so it must not be used to bypass the runtime dispatcher.

## Runtime progress boundary

The diagnostic owns no standardized progress or log artifact. A real scan is
one `emailgrab` producer; its selected collectors remain nested work and are
never added separately to a VAPTScan progress denominator.

Use the public command to validate a specific collector against an authorized
target:

```bash
/usr/bin/emailgrab example.com --tools web
/usr/bin/emailgrab example.com --tools whois
/usr/bin/emailgrab example.com --tools search
```

Use non-scanning checks for installation verification:

```bash
/usr/bin/emailgrab --help
sudo -H -u aiuser /home/aiuser/.local/share/vantage/emailgrab/venv/bin/python -m pip check
```

The dispatcher resolves the fixed passwd account `aiuser`, supplies
`HOME=/home/aiuser`, removes caller Python and credential variables, and owns
the private progress/report paths. The internal diagnostic is retained for
maintainer debugging only; it must be entered from an already dispatched
`aiuser` maintenance context if deeper investigation is required.

**Copyright (c) 2026-2036 Andrea Bodei - All rights reserved.**
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
