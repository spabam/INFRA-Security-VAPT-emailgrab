<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
# EmailGrab tests — architecture

**Folder:** `Security/VAPT/INFO/OSINT/emailgrab/tests/`

**Authors:** INFRA AI OU (main author), with the help of Haxor AI OU and Yameveo.

Local regression tests of EmailGrab: collectors, address recognition, local
crawling, report reuse, runtime identity, endpoint scheduling, retries and
harvesting. They run with `unittest` discovery as `aiuser`; HTTP tests use
local servers or stubs instead of external targets.

## Technology

- Python `unittest`; one Bash test that sources installer helpers.

## Contents

| File | Role |
| --- | --- |
| `test_emailgrab_common.py` | Address extraction and validation of the shared library |
| `test_emailgrab_local.py` | Runner, installer and collector contracts: progress budgets with dynamic subdomain work, fail-closed runners outside managed dispatch, setup scripts under the fixed account, EmailHarvester and theHarvester integration |
| `test_emailgrab_harvest.py` | Report harvesting keeps complete TXT and JSON results |
| `test_extra_sources.py`, `test_search_dorks.py`, `test_smtp_permutation.py` | The passive extra sources, search query construction and the SMTP permutation helper |
| `test_web_service_discovery.py`, `test_web_endpoint_runner.py` | Port-aware web-service discovery and the bounded endpoint crawler pool |
| `test_subdomain_report_reuse.py` | Reuse of Subdomain Finder reports |
| `test_helper_runtime_identity.py` | Static contracts of the setup and collector helpers' fixed identity |
| `test_installer_caller_report_compat.py`, `test_installer_http_scheme_compat.py`, `test_installer_log_lifecycle_compat.py` | Installer-staged report reuse, the packaged HTTP probe and log pipe shutdown |
| `test_installer_preflight.sh` | Installer phase helpers, sourced without running the installer |

## Related documents

- [EmailGrab architecture](../ARCHITECTURE.md): the component under test.
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
