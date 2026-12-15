<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
# EmailGrab maintainer notes — architecture

**Folder:** `Security/VAPT/INFO/OSINT/emailgrab/memory/`

**Authors:** INFRA AI OU (main author), with the help of Haxor AI OU and Yameveo.

Short maintainer notes on how EmailGrab is built and tested and how its
progress percentage is calculated. The README and the runner guide link the
progress note as the reference for the calculation. No code reads this
folder.

## Contents

| File | Role |
| --- | --- |
| `MEMORY.md` | Index of the two notes |
| `build-test-workflow.md` | How to install (workspace installer as `aiuser`), test (`unittest` discovery) and where outputs and shared helpers live |
| `progress-calculation.md` | Endpoint concurrency (10 crawlers by default) and the progress plan: phase budgets, frozen denominators after subdomain discovery, the split of each web collector's share, single-writer updates and report-gated completion |

## Related documents

- [EmailGrab architecture](../ARCHITECTURE.md): the component these notes
  describe.
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
