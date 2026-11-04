#!/usr/bin/env python3
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
"""Static contracts for EmailGrab's internal setup and collector helpers."""

from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


class HelperRuntimeIdentityTests(unittest.TestCase):
    def test_shared_guard_is_fixed_and_fail_closed(self) -> None:
        source = (SCRIPTS / "setup_runtime.sh").read_text(encoding="utf-8")
        self.assertIn("emailgrab_collector_require_dispatched_aiuser()", source)
        self.assertIn("emailgrab_load_runtime_identity()", source)
        self.assertIn("/usr/libexec/vantage/runtime-identity.sh", source)
        self.assertIn("vantage_runtime_assert_current_user", source)
        self.assertIn('"${VANTAGE_DISPATCHED:-0}" != 1', source)
        self.assertIn('export HOME="$VANTAGE_RUNTIME_HOME"', source)
        self.assertIn(
            'export EMAILGRAB_VENV_DIR="${VANTAGE_RUNTIME_XDG_DATA_HOME}/vantage/emailgrab/venv"',
            source,
        )
        self.assertIn('export VIRTUAL_ENV="$EMAILGRAB_VENV_DIR"', source)
        self.assertIn("unset PYTHONHOME PYTHONPATH", source)
        # The standalone-setup entry point must itself invoke the fixed-aiuser
        # guard, so wrapping it (emailgrab_setup_begin) cannot silently drop the
        # identity check that the standalone setup helpers rely on.
        begin = source.index("emailgrab_setup_begin()")
        self.assertIn(
            "emailgrab_setup_require_aiuser || return $?", source[begin:]
        )

    def test_every_collector_runner_uses_shared_guard_before_python(self) -> None:
        runners = (
            "run_email_checker.sh",
            "run_emailharvester_checker.sh",
            "run_gpg_email_checker.sh",
            "run_search_email_checker.sh",
            "run_theharvester_checker.sh",
            "run_whois_email_checker.sh",
        )
        for name in runners:
            with self.subTest(runner=name):
                source = (SCRIPTS / name).read_text(encoding="utf-8")
                self.assertIn('. "$SCRIPT_DIR/setup_runtime.sh"', source)
                guard = source.index(
                    "emailgrab_collector_require_dispatched_aiuser || exit $?"
                )
                venv = source.index(
                    'VENV_DIR="$EMAILGRAB_VENV_DIR"'
                )
                self.assertLess(guard, venv)

    def test_standalone_setup_helpers_are_fixed_to_aiuser(self) -> None:
        # Each standalone dependency-setup helper enters through
        # emailgrab_setup_begin, which runs the fixed-aiuser guard
        # (emailgrab_setup_require_aiuser, verified above) fail-closed before any
        # pip work. The guard must be reached before the component venv is used.
        for name in (
            "setup_emailharvester.sh",
            "setup_gpg.sh",
            "setup_search.sh",
            "setup_whois.sh",
        ):
            with self.subTest(setup=name):
                source = (SCRIPTS / name).read_text(encoding="utf-8")
                self.assertIn('. "${EMAILGRAB_SETUP_DIR}/setup_runtime.sh"', source)
                guard = source.index("emailgrab_setup_begin || exit $?")
                venv = source.index("emailgrab_runtime_python")
                self.assertLess(guard, venv)


if __name__ == "__main__":
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
