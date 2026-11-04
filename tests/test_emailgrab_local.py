#!/usr/bin/env python3
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
# VANTAGE / INFRA AI OU PROJECT NOTICE
# Project-maintained VAPT integration by Andrea Bodei and INFRA AI OU for the
# VANTAGE project under the European Commission DIGITAL programme.
# AUTHORIZED USE ONLY: governments, companies, professionals, and other entities
# may use these tools only with explicit permission to perform VAPT against each
# specific target and only within the approved scope and rules of engagement.
# This repository grants no explicit or implicit authorization to test any target.
# Andrea Bodei, INFRA AI OU, the VANTAGE project, the DIGITAL programme, and the
# European Commission disclaim responsibility for unauthorized use or misuse.
# See PROJECT_NOTICE.md; applicable licenses and upstream notices remain authoritative.

import os
import sys
import json
import subprocess
import tempfile
import threading
import unittest
import requests
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))


def make_import_cli_runner(directory: Path) -> Path:
    """Create a test-only adapter that calls an engine's importable main()."""
    runner = directory / "import-cli-runner"
    runner.write_text(
        f"""#!{sys.executable}
import importlib.util
import os
import sys

script = os.path.abspath(sys.argv[1])
arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(script))
spec = importlib.util.spec_from_file_location("emailgrab_test_engine", script)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
sys.argv = [script, *arguments]
result = module.main()
raise SystemExit(result if isinstance(result, int) else 0)
""",
        encoding="utf-8",
    )
    runner.chmod(0o755)
    return runner

from email_checker import EmailChecker
from github_email_checker import GitHubEmailChecker
from email_result_merger import extract_emails, merge_sources
from search_email_checker import SearchEmailChecker
from subdomain_result_parser import parse_file


class LocalSiteHandler(BaseHTTPRequestHandler):
    pages = {
        "/": """
            <html>
              <body>
                root@example.test
                <a href="/contact">Contact</a>
                <a href="/contact#again">Duplicate fragment</a>
              </body>
            </html>
        """,
        "/contact": """
            <html>
              <body>
                contact@example.test
                <a href="/team">Team</a>
                <a href="/">Home</a>
              </body>
            </html>
        """,
        "/team": "<html><body>team@example.test</body></html>",
    }

    def log_message(self, format, *args):
        return

    def do_GET(self):
        body = self.pages.get(self.path)
        if body is None:
            self.send_response(404)
            self.end_headers()
            return

        encoded = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


class LocalServer:
    def __enter__(self):
        self.server = HTTPServer(("127.0.0.1", 0), LocalSiteHandler)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.daemon = True
        self.thread.start()
        host, port = self.server.server_address
        self.url = f"http://{host}:{port}/"
        return self

    def __exit__(self, exc_type, exc, tb):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class FakeResponse:
    status_code = 200
    text = "<html><body><div class='result'>search@example.test</div></body></html>"
    content = text.encode("utf-8")

    def raise_for_status(self):
        return None


class FakeSession:
    def __init__(self):
        self.verify_values = []

    def get(self, url, params=None, timeout=None, verify=True):
        self.verify_values.append(verify)
        return FakeResponse()


class FakeTLSPageSession:
    def __init__(self):
        self.verify_values = []

    def get(self, url, timeout=None, allow_redirects=True, verify=True):
        self.verify_values.append(verify)
        if verify:
            raise requests.exceptions.SSLError("fixture certificate failure")
        return FakeResponse()


class EmailGrabLocalTests(unittest.TestCase):
    def test_unmanaged_progress_uses_canonical_stdout_and_paired_names(self):
        runner = ROOT / "run_enumeration.sh"
        with tempfile.TemporaryDirectory() as tmpdir:
            script = r'''
set -euo pipefail
export EMAILGRAB_SOURCE_ONLY=true
source "$1"
SILENT=false
VAPTSCAN_MANAGED_PROGRESS=0
RUN_SUBDOMAINS=false
EMAIL_TOOL_STEPS=1
ORIGINAL_TARGET_COUNT=1
printf 'files=%s|%s\n' "$(basename "$EMAILGRAB_PROGRESS_FILE")" "$(basename "$EMAILGRAB_LOG_FILE")"
progress_init
progress_complete
'''
            result = subprocess.run(
                ["bash", "-c", script, "emailgrab-style-test", str(runner)],
                cwd=tmpdir,
                env={**os.environ, "EMAILGRAB_INVOCATION_DIR": tmpdir},
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            lines = result.stdout.splitlines()
            progress_name, log_name = lines[0].removeprefix("files=").split("|")
            self.assertRegex(
                progress_name,
                r"^\.emailgrab\.\d+\.\d{8}T\d{15}Z\.progress$",
            )
            self.assertEqual(log_name, progress_name.removesuffix(".progress") + ".log")
            self.assertRegex(lines[1], r"^Progress: \[[#-]{32}\] +0[.]0%$")
            self.assertEqual(
                lines[2], "Progress: [################################] 100.0%"
            )
            progress = Path(tmpdir) / progress_name
            self.assertEqual(progress.read_text(encoding="utf-8"), "100")
            self.assertEqual(progress.stat().st_mode & 0o777, 0o600)

    def test_managed_progress_file_handles_dynamic_subdomain_work(self):
        runner = ROOT / "run_enumeration.sh"
        with tempfile.TemporaryDirectory() as tmpdir:
            progress = Path(tmpdir) / "emailgrab.progress"
            script = r'''
set -euo pipefail
export EMAILGRAB_SOURCE_ONLY=true
source "$1"
SILENT=true
VAPTSCAN_MANAGED_PROGRESS=1
RUN_SUBDOMAINS=true
EMAIL_TOOL_STEPS=2
ORIGINAL_TARGET_COUNT=1
progress_init
printf '%s\n' "$(<"$EMAILGRAB_PROGRESS_FILE")"
progress_update original
progress_update original
printf '%s\n' "$(<"$EMAILGRAB_PROGRESS_FILE")"
progress_update discovery
printf '%s\n' "$(<"$EMAILGRAB_PROGRESS_FILE")"
progress_set_expanded_total 4
printf '%s\n' "$(<"$EMAILGRAB_PROGRESS_FILE")"
for _ in 1 2 3 4; do
    progress_update expanded
    printf '%s\n' "$(<"$EMAILGRAB_PROGRESS_FILE")"
done
progress_complete
printf '%s\n' "$(<"$EMAILGRAB_PROGRESS_FILE")"
'''
            result = subprocess.run(
                ["bash", "-c", script, "emailgrab-progress-test", str(runner)],
                env={
                    **os.environ,
                    "EMAILGRAB_PROGRESS_FILE": str(progress),
                    "VAPTSCAN_MANAGED_PROGRESS": "1",
                },
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                result.stdout.splitlines(),
                ["0", "45", "55", "55", "65", "75", "85", "95", "100"],
            )
            self.assertNotIn("Progress:", result.stdout)
            self.assertEqual(progress.read_text(encoding="utf-8"), "100")

    def test_fractional_web_progress_uses_phase_budget_without_double_counting(self):
        script = r'''
export EMAILGRAB_SOURCE_ONLY=true
source "$1"
VAPTSCAN_MANAGED_PROGRESS=1
EMAILGRAB_PROGRESS_FILE=""
RUN_SUBDOMAINS=true
EMAIL_TOOL_STEPS=2
ORIGINAL_TARGET_COUNT=1
progress_init
PROGRESS_ORIGINAL_DONE=2
PROGRESS_DISCOVERY_DONE=1
progress_set_expanded_total 8
PROGRESS_EXPANDED_DONE=5
for fraction in 0 1000 5250 9500 10000; do
    progress_calculate expanded "$fraction"
    printf '\n'
done
progress_emit "$(progress_calculate expanded 10000)"
progress_update expanded
printf '%s\n' "$LAST_PROGRESS_PERCENT"
progress_emit 84.75
printf '%s\n' "$LAST_PROGRESS_PERCENT"
PROGRESS_EXPANDED_DONE=8
progress_emit "$(progress_calculate)"
printf '%s\n' "$LAST_PROGRESS_PERCENT"
progress_complete
printf '%s\n' "$LAST_PROGRESS_PERCENT"
'''
        result = subprocess.run(
            ["bash", "-c", script, "fractional-progress-test", str(ROOT / "run_enumeration.sh")],
            capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(),
                         ["80", "80.50", "82.62", "84.75", "85", "85", "85", "95", "100"])

    def test_web_only_and_multiple_original_targets_receive_correct_progress_share(self):
        script = r'''
export EMAILGRAB_SOURCE_ONLY=true
source "$1"
RUN_SUBDOMAINS=false
PROGRESS_ORIGINAL_TOTAL=1
for fraction in 1000 5250 9500 10000; do
    progress_calculate original "$fraction"
    printf '\n'
done
PROGRESS_ORIGINAL_TOTAL=2
PROGRESS_ORIGINAL_DONE=1
progress_calculate original 5250
printf '\n'
render_progress_line 82.62
'''
        result = subprocess.run(
            ["bash", "-c", script, "web-only-progress-test", str(ROOT / "run_enumeration.sh")],
            capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines()[:5], ["9.50", "49.87", "90.25", "95", "72.43"])
        self.assertRegex(result.stdout.splitlines()[5], r"^Progress: \[[#-]{32}\] +82[.]62%$")

    def test_installer_fails_when_any_non_preflight_phase_fails(self):
        installer_text = (ROOT / "installer.sh").read_text(encoding="utf-8")
        invocation = 'main "$@"'
        source_guard = 'if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then'
        self.assertIn(source_guard, installer_text)
        self.assertIn(invocation, installer_text.rsplit(source_guard, 1)[1])
        installer_library = installer_text.rsplit(source_guard, 1)[0]

        phases = ("phase_tools", "phase_package", "verify_install")
        for failed_phase in phases:
            with self.subTest(failed_phase=failed_phase), tempfile.TemporaryDirectory() as tmpdir:
                tmp = Path(tmpdir)
                library = tmp / "installer-library.sh"
                library.write_text(installer_library, encoding="utf-8")
                (tmp / "logs").mkdir()
                overrides = []
                for phase in ("phase_preflight", *phases):
                    return_code = 1 if phase == failed_phase else 0
                    overrides.append(f"{phase}() {{ return {return_code}; }}")

                script = "\n".join(
                    [
                        f'source "{library}"',
                        "log() { :; }",
                        "print_summary() { :; }",
                        *overrides,
                        "main",
                    ]
                )
                result = subprocess.run(
                    ["bash", "-c", script],
                    capture_output=True,
                    text=True,
                )

                self.assertNotEqual(result.returncode, 0, result.stderr)

    def test_runner_scripts_fail_closed_outside_managed_dispatch(self):
        cases = (
            ("run_emailharvester_checker.sh", "EmailHarvester email search failed"),
            ("run_gpg_email_checker.sh", "GPG email search failed"),
            ("run_theharvester_checker.sh", "TheHarvester email search failed"),
        )

        for script_name, expected_message in cases:
            with self.subTest(script=script_name):
                result = subprocess.run(
                    ["bash", str(SCRIPTS / script_name), "example.test"],
                    capture_output=True,
                    text=True,
                )

                self.assertEqual(result.returncode, 77, result.stderr)
                self.assertIn("must enter through /usr/bin/emailgrab", result.stderr)
                source = (SCRIPTS / script_name).read_text(encoding="utf-8")
                self.assertIn(expected_message, source)

    def test_setup_scripts_resolve_requirements_independent_of_cwd(self):
        for script_name in ("setup_search.sh", "setup_whois.sh"):
            with self.subTest(script=script_name):
                source = (SCRIPTS / script_name).read_text(encoding="utf-8")
                self.assertIn('${PROJECT_DIR}/data/requirements.txt', source)
                self.assertIn('setup_runtime.sh', source)

    def test_standalone_pip_setups_require_fixed_aiuser(self):
        guard = (SCRIPTS / "setup_runtime.sh").read_text(encoding="utf-8")
        self.assertIn('runtime-identity.sh', guard)
        self.assertIn('vantage_runtime_assert_current_user', guard)
        self.assertIn('vantage_run_as_runtime_user', guard)
        self.assertIn('PIP_REQUIRE_VIRTUALENV=1', guard)
        # emailgrab_setup_begin runs emailgrab_setup_require_aiuser fail-closed in
        # its preflight identity phase, so a standalone setup helper is fixed to
        # aiuser by entering through emailgrab_setup_begin before any pip work.
        self.assertIn('emailgrab_setup_require_aiuser || return $?', guard)
        for script_name in (
            "setup_search.sh",
            "setup_whois.sh",
            "setup_gpg.sh",
            "setup_emailharvester.sh",
        ):
            with self.subTest(script=script_name):
                source = (SCRIPTS / script_name).read_text(encoding="utf-8")
                guard_at = source.index('emailgrab_setup_begin || exit $?')
                pip_at = source.index('emailgrab_runtime_python')
                self.assertLess(guard_at, pip_at)

    def test_emailgrab_readmes_direct_operators_to_managed_aiuser_installer(self):
        for readme in (ROOT / "README.md", ROOT / "reports" / "README.md"):
            with self.subTest(readme=readme.name):
                text = readme.read_text(encoding="utf-8")
                self.assertIn("sudo ./installer.sh --only INFO", text)
                self.assertIn(
                    "/home/aiuser/.local/share/vantage/emailgrab/venv",
                    text,
                )
                self.assertNotIn("pip install -r", text)

    def test_default_emailharvester_dependency_and_console_are_audited(self):
        requirements = (ROOT / "data" / "requirements.txt").read_text(encoding="utf-8")
        installer = (ROOT / "installer.sh").read_text(encoding="utf-8")

        self.assertIn("EmailHarvester==2.0.1", requirements.splitlines())
        self.assertIn('${VENV_DIR}/bin/emailharvester" --help', installer)
        self.assertIn("EmailHarvester dependency audit", installer)

    def test_theharvester_checker_uses_upstream_case_sensitive_command(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            import_runner = make_import_cli_runner(tmp)
            argument_log = tmp / "theharvester-arguments.txt"
            fake_command = tmp / "theHarvester"
            fake_command.write_text(
                "#!/bin/sh\n"
                "printf '%s|%s\\n' \"$0\" \"$*\" >> \"$THEHARVESTER_ARGUMENT_LOG\"\n"
                "if [ \"${1:-}\" = --help ]; then exit 0; fi\n"
                "printf '%s\\n' 'Admin@Example.Test'\n",
                encoding="utf-8",
            )
            fake_command.chmod(0o755)
            output = tmp / "emails.txt"

            result = subprocess.run(
                [
                    str(import_runner),
                    str(SCRIPTS / "theharvester_checker.py"),
                    "example.test",
                    "--output",
                    str(output),
                ],
                env={
                    **os.environ,
                    "PATH": tmpdir,
                    "THEHARVESTER_ARGUMENT_LOG": str(argument_log),
                },
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            invocations = argument_log.read_text(encoding="utf-8").splitlines()
            self.assertEqual(Path(invocations[0].split("|", 1)[0]).name, "theHarvester")
            self.assertEqual(invocations[0].split("|", 1)[1], "--help")
            self.assertEqual(
                invocations[1].split("|", 1)[1],
                "-d example.test -b all",
            )
            self.assertIn("admin@example.test", output.read_text(encoding="utf-8"))

    def test_theharvester_checker_returns_nonzero_when_command_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            import_runner = make_import_cli_runner(Path(tmpdir))
            result = subprocess.run(
                [
                    str(import_runner),
                    str(SCRIPTS / "theharvester_checker.py"),
                    "example.test",
                ],
                env={**os.environ, "PATH": tmpdir},
                capture_output=True,
                text=True,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Errors: 1", result.stdout)

    def test_theharvester_setup_preserves_isolated_application_environment(self):
        setup_path = SCRIPTS / "setup_theharvester.sh"
        setup = setup_path.read_text(encoding="utf-8")

        self.assertIn(
            "https://github.com/laramies/theHarvester.git",
            setup,
        )
        self.assertIn(
            'THEHARVESTER_VENV_DIR="${VANTAGE_RUNTIME_XDG_DATA_HOME}/vantage/theharvester/venv"',
            setup,
        )
        self.assertIn('${USER_LOCAL_BIN}/theHarvester', setup)
        self.assertNotIn("-m pip install theharvester", setup.lower())
        self.assertNotIn("vantage/emailgrab/venv", setup)
        self.assertIn('run_as_actual_user()', setup)
        self.assertIn('vantage_run_as_runtime_user "$@"', setup)

    def test_theharvester_is_advertised_through_managed_aiuser_installer(self):
        documents = (
            ROOT / "README.md",
            SCRIPTS / "README_setup.md",
            SCRIPTS / "README_run_enumeration.md",
            SCRIPTS / "README_theharvester_checker.md",
        )
        document_texts = []
        for document in documents:
            with self.subTest(document=document.name):
                text = document.read_text(encoding="utf-8")
                document_texts.append(text)
                self.assertIn("aiuser", text)
                self.assertIn("theharvester", text.lower())
        self.assertIn(
            "sudo ./installer.sh --only INFO", "\n".join(document_texts)
        )

    def test_runtime_and_setup_scripts_use_emailgrab_environment(self):
        canonical = 'EMAILGRAB_VENV_DIR'
        installer = (ROOT / "installer.sh").read_text(encoding="utf-8")
        scripts = [
            ROOT / "run_enumeration.sh",
            *(SCRIPTS.glob("run_*.sh")),
            *(
                script
                for script in SCRIPTS.glob("setup_*.sh")
                if script.name not in ("setup_theharvester.sh", "setup_runtime.sh")
            ),
        ]

        self.assertIn(
            '${INSTALL_HOME}/.local/share/vantage/emailgrab',
            installer,
        )
        self.assertIn('VENV_DIR="${EMAILGRAB_DATA_DIR}/venv"', installer)
        self.assertNotIn('VENV_DIR="${VANTAGE_RUNTIME_VENV}"', installer)
        self.assertIn('installer_python_requirements_consistent', installer)
        self.assertIn('EmailGrab scoped dependency audit', installer)
        self.assertNotIn('"${VENV_DIR}/bin/python" -m pip check', installer)
        run_as_user = installer.split("run_as_install_user() {", 1)[1].split(
            "\n}", 1
        )[0]
        self.assertIn('vantage_run_as_runtime_user "$@"', run_as_user)
        self.assertTrue(scripts)
        for script in scripts:
            with self.subTest(script=script.name):
                self.assertIn(canonical, script.read_text(encoding="utf-8"))

    def test_installer_rejects_symlinked_scoped_venv_without_privileged_repair(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            managed_home = root / "home"
            component_root = managed_home / ".local/share/vantage/emailgrab"
            unrelated = root / "unrelated"
            marker = root / "privileged-called"
            component_root.mkdir(parents=True)
            unrelated.mkdir()
            (component_root / "venv").symlink_to(unrelated, target_is_directory=True)
            script = f"""
source "{ROOT / 'installer.sh'}"
INSTALL_HOME="{managed_home}"
INSTALL_USER="$(id -un)"
INSTALL_GROUP="$(id -gn)"
run_as_install_user() {{ "$@"; }}
run_privileged() {{ : >"{marker}"; "$@"; }}
if ensure_install_user_dir "$INSTALL_HOME/.local/share/vantage/emailgrab/venv"; then
  exit 10
fi
test ! -e "{marker}"
"""
            result = subprocess.run(
                ["bash", "-c", script],
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Refusing unsafe managed directory component", result.stderr)
        installer = (ROOT / "installer.sh").read_text(encoding="utf-8")
        helper = installer.split("ensure_install_user_dir() {", 1)[1].split(
            "\n}", 1
        )[0]
        self.assertNotIn("chown -R", helper)
        ensure_dirs = installer.split("ensure_dirs() {", 1)[1].split("\n}", 1)[0]
        self.assertIn('[[ -L "${LOG_FILE}"', ensure_dirs)
        self.assertNotIn('run_privileged touch "${LOG_FILE}"', ensure_dirs)
        self.assertNotIn('run_privileged chown', ensure_dirs)

    def test_runner_resolves_emailgrab_environment_from_passwd(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            script = f"""
export HOME="{tmpdir}"
export EMAILGRAB_SOURCE_ONLY=true
source "{ROOT / 'run_enumeration.sh'}"
printf '%s\n' "$VENV_DIR" "$VENV_BIN" "$VENV_PY"
"""
            result = subprocess.run(
                ["bash", "-c", script],
                check=True,
                capture_output=True,
                text=True,
            )

        expected = Path("/home/aiuser/.local/share/vantage/emailgrab/venv")
        self.assertEqual(
            result.stdout.splitlines(),
            [str(expected), str(expected / "bin"), str(expected / "bin" / "python")],
        )

    def test_tor_mode_wraps_network_commands_with_torproxy(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            torproxy = Path(tmpdir) / "torproxy"
            torproxy.write_text(
                "#!/bin/sh\nprintf 'proxied:'\nprintf ' %s' \"$@\"\nprintf '\\n'\n",
                encoding="utf-8",
            )
            torproxy.chmod(0o755)
            script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
TOR_ENABLED=true
PATH="{tmpdir}:$PATH"
network_command scanner --flag value
"""
            result = subprocess.run(
                ["bash", "-c", script],
                check=True,
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.stdout.strip(), "proxied: scanner --flag value")

    def test_tor_option_is_documented(self):
        result = subprocess.run(
            ["bash", str(ROOT / "run_enumeration.sh"), "--help"],
            check=True,
            capture_output=True,
            text=True,
        )

        self.assertIn("--tor", result.stdout)

    def test_subdomain_integration_is_documented_in_both_help_surfaces(self):
        commands = (
            ["bash", str(ROOT / "run_enumeration.sh"), "--help"],
            ["bash", str(SCRIPTS / "emailgrab.wrapper"), "--help"],
        )

        for command in commands:
            with self.subTest(command=command):
                result = subprocess.run(
                    command,
                    check=True,
                    capture_output=True,
                    text=True,
                )
                help_text = result.stdout
                self.assertIn("/opt/infrascan/bin/subdomain", help_text)
                self.assertIn(
                    "--tools subdomains,web,whois,webfinder",
                    help_text,
                )
                self.assertIn("--skip-tools subdomains", help_text)

    def test_automatic_email_output_is_documented_in_both_help_surfaces(self):
        commands = (
            ["bash", str(ROOT / "run_enumeration.sh"), "--help"],
            ["bash", str(SCRIPTS / "emailgrab.wrapper"), "--help"],
        )

        for command in commands:
            with self.subTest(command=command):
                result = subprocess.run(
                    command,
                    check=True,
                    capture_output=True,
                    text=True,
                )
                self.assertIn(
                    "<normalized-target>.emails.txt",
                    result.stdout,
                )
                self.assertIn("one per line", result.stdout)

    def test_ipv6_target_normalization_preserves_scoped_and_unscoped_hosts(self):
        script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
printf 'plain=%s\n' "$(extract_domain 'http://[2001:db8::1]:8080/path')"
printf 'scoped=%s\n' "$(normalize_target_hostname 'https://[fe80::1%25eth0]:8443/')"
"""
        result = subprocess.run(
            ["bash", "-c", script],
            check=True,
            capture_output=True,
            text=True,
        )

        values = dict(line.split("=", 1) for line in result.stdout.splitlines())
        self.assertEqual(values["plain"], "2001:db8::1")
        self.assertEqual(values["scoped"], "fe80::1%eth0")

    def test_explicit_root_url_does_not_duplicate_baseline_endpoint(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            endpoints = Path(tmpdir) / "endpoints.txt"
            script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
: > "{endpoints}"
append_baseline_web_endpoints 'https://Example.Test/' "{endpoints}" example.test
"""
            subprocess.run(
                ["bash", "-c", script],
                check=True,
                capture_output=True,
                text=True,
            )

            self.assertEqual(
                endpoints.read_text(encoding="utf-8").splitlines(),
                ["https://example.test", "http://example.test"],
            )

    def test_all_port_web_crawling_is_documented_in_both_help_surfaces(self):
        commands = (
            ["bash", str(ROOT / "run_enumeration.sh"), "--help"],
            ["bash", str(SCRIPTS / "emailgrab.wrapper"), "--help"],
        )

        for command in commands:
            with self.subTest(command=command):
                result = subprocess.run(
                    command,
                    check=True,
                    capture_output=True,
                    text=True,
                )
                self.assertIn("/opt/infrascan/bin/portscan", result.stdout)
                self.assertIn("managed Nmap", result.stdout)
                self.assertIn("Every open TCP port", result.stdout)

    def test_full_mode_is_documented_in_both_help_surfaces(self):
        commands = (
            ["bash", str(ROOT / "run_enumeration.sh"), "--help"],
            ["bash", str(SCRIPTS / "emailgrab.wrapper"), "--help"],
        )

        for command in commands:
            with self.subTest(command=command):
                result = subprocess.run(
                    command,
                    check=True,
                    capture_output=True,
                    text=True,
                )
                self.assertIn("--full", result.stdout)
                self.assertIn("domainscan", result.stdout)
                self.assertIn("before or after", result.stdout)

    def test_full_option_is_valid_before_or_after_target(self):
        argument_orders = (
            ("--full", "example.test"),
            ("example.test", "--full"),
        )

        for order in argument_orders:
            with self.subTest(order=order), tempfile.TemporaryDirectory() as tmpdir:
                test_venv = Path(sys.executable).parent.parent
                script = f"""
EMAILGRAB_SOURCE_ONLY=true
EMAILGRAB_DOMAINSCAN_BIN=
EMAILGRAB_SUBDOMAIN_BIN=
source "{ROOT / 'run_enumeration.sh'}"
VENV_DIR="{test_venv}"
VENV_BIN="$VENV_DIR/bin"
VENV_PY="{sys.executable}"
main "$@" --tools subdomains --silent
"""
                result = subprocess.run(
                    [
                        "bash",
                        "-c",
                        script,
                        "emailgrab-argument-order-test",
                        *order,
                    ],
                    cwd=tmpdir,
                    capture_output=True,
                    text=True,
                )

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue((Path(tmpdir) / "example.test.emails.txt").is_file())

    def test_valid_cached_empty_portscan_report_skips_both_scanners(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            report = tmp / "example.test.portscan.json"
            report.write_text(
                json.dumps(
                    {
                        "meta": {
                            "target": "example.test",
                            "scan_type": "TCP",
                            "exit_code": 0,
                        },
                        "hosts": [],
                    }
                ),
                encoding="utf-8",
            )
            portscan_marker = tmp / "portscan-ran"
            nmap_marker = tmp / "nmap-ran"
            fake_portscan = tmp / "portscan"
            fake_nmap = tmp / "nmap"
            fake_portscan.write_text(
                f"#!/bin/sh\nprintf ran > '{portscan_marker}'\n",
                encoding="utf-8",
            )
            fake_nmap.write_text(
                f"#!/bin/sh\nprintf ran > '{nmap_marker}'\n",
                encoding="utf-8",
            )
            fake_portscan.chmod(0o755)
            fake_nmap.chmod(0o755)
            work = tmp / "work"
            work.mkdir()
            ports = work / "ports.tsv"
            import_runner = make_import_cli_runner(tmp)

            script = f"""
export EMAILGRAB_SOURCE_ONLY=true
export EMAILGRAB_INVOCATION_DIR="{tmp}"
export EMAILGRAB_PORTSCAN_BIN="{fake_portscan}"
export EMAILGRAB_NMAP_BIN="{fake_nmap}"
source "{ROOT / 'run_enumeration.sh'}"
VENV_PY="{import_runner}"
TARGET_WORK_DIR="{work}"
discover_web_open_ports example.test "{ports}"
"""
            result = subprocess.run(
                ["bash", "-c", script],
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(ports.read_text(encoding="utf-8"), "")
            self.assertFalse(portscan_marker.exists())
            self.assertFalse(nmap_marker.exists())

    def test_portscan_has_priority_and_its_report_supplies_open_ports(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            portscan_marker = tmp / "portscan-ran"
            nmap_marker = tmp / "nmap-ran"
            fake_portscan = tmp / "portscan"
            fake_nmap = tmp / "nmap"
            fake_portscan.write_text(
                "#!/bin/sh\n"
                f"printf '%s\\n' \"$@\" > '{portscan_marker}'\n"
                "printf '%s\\n' "
                "'{\"meta\":{\"target\":\"example.test\","
                "\"scan_type\":\"TCP\",\"exit_code\":0},"
                "\"hosts\":[{\"ports\":[{\"protocol\":\"tcp\","
                "\"port\":8080,\"state\":\"open\","
                "\"service\":{\"name\":\"unknown\"}}]}]}' "
                "> example.test.portscan.json\n",
                encoding="utf-8",
            )
            fake_nmap.write_text(
                f"#!/bin/sh\nprintf ran > '{nmap_marker}'\n",
                encoding="utf-8",
            )
            fake_portscan.chmod(0o755)
            fake_nmap.chmod(0o755)
            work = tmp / "work"
            work.mkdir()
            ports = work / "ports.tsv"
            import_runner = make_import_cli_runner(tmp)

            script = f"""
export EMAILGRAB_SOURCE_ONLY=true
export EMAILGRAB_INVOCATION_DIR="{tmp}"
export EMAILGRAB_PORTSCAN_BIN="{fake_portscan}"
export EMAILGRAB_NMAP_BIN="{fake_nmap}"
source "{ROOT / 'run_enumeration.sh'}"
VENV_PY="{import_runner}"
TARGET_WORK_DIR="{work}"
discover_web_open_ports example.test "{ports}"
"""
            result = subprocess.run(
                ["bash", "-c", script],
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(portscan_marker.exists())
            self.assertFalse(nmap_marker.exists())
            self.assertEqual(ports.read_text(encoding="utf-8").split("\t", 1)[0], "8080")
            portscan_args = portscan_marker.read_text(encoding="utf-8").splitlines()
            self.assertIn("--tcp-scanner", portscan_args)
            self.assertIn("--range", portscan_args)
            self.assertIn("1-65535", portscan_args)

    def test_nmap_is_used_when_portscan_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            nmap_marker = tmp / "nmap-ran"
            fake_nmap = tmp / "nmap"
            fake_nmap.write_text(
                "#!/bin/sh\n"
                "if [ \"${1:-}\" = --version ]; then\n"
                "  printf '%s\\n' 'Nmap version 7.99 ( https://nmap.org )'\n"
                "  exit 0\n"
                "fi\n"
                f"printf '%s\\n' \"$@\" > '{nmap_marker}'\n"
                "output=\n"
                "while [ \"$#\" -gt 0 ]; do\n"
                "  if [ \"$1\" = -oX ]; then output=$2; shift 2; else shift; fi\n"
                "done\n"
                "printf '%s\\n' "
                "'<nmaprun scanner=\"nmap\" args=\"nmap example.test\">"
                "<host><ports><port protocol=\"tcp\" portid=\"3000\">"
                "<state state=\"open\"/><service name=\"ppp\"/>"
                "</port></ports></host></nmaprun>' > \"$output\"\n",
                encoding="utf-8",
            )
            fake_nmap.chmod(0o755)
            work = tmp / "work"
            work.mkdir()
            ports = work / "ports.tsv"
            import_runner = make_import_cli_runner(tmp)

            script = f"""
export EMAILGRAB_SOURCE_ONLY=true
export EMAILGRAB_INVOCATION_DIR="{tmp}"
export EMAILGRAB_PORTSCAN_BIN=
export EMAILGRAB_NMAP_BIN="{fake_nmap}"
source "{ROOT / 'run_enumeration.sh'}"
VENV_PY="{import_runner}"
TARGET_WORK_DIR="{work}"
discover_web_open_ports example.test "{ports}"
"""
            result = subprocess.run(
                ["bash", "-c", script],
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(nmap_marker.exists())
            self.assertEqual(ports.read_text(encoding="utf-8").split("\t", 1)[0], "3000")
            self.assertIn(
                "-p-",
                nmap_marker.read_text(encoding="utf-8").splitlines(),
            )

    def test_web_checker_crawls_and_merges_email_from_reported_nonstandard_port(self):
        with LocalServer() as server, tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            port = server.server.server_address[1]
            report = tmp / "127.0.0.1.portscan.json"
            report.write_text(
                json.dumps(
                    {
                        "meta": {
                            "target": "127.0.0.1",
                            "scan_type": "TCP",
                            "exit_code": 0,
                        },
                        "hosts": [
                            {
                                "ports": [
                                    {
                                        "protocol": "tcp",
                                        "port": port,
                                        "state": "open",
                                        "service": {"name": "unknown"},
                                    }
                                ]
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            work = tmp / "work"
            work.mkdir()
            web_emails = work / "web-emails.txt"
            import_runner = make_import_cli_runner(tmp)

            script = f"""
export EMAILGRAB_SOURCE_ONLY=true
export EMAILGRAB_INVOCATION_DIR="{tmp}"
export EMAILGRAB_PORTSCAN_BIN=
export EMAILGRAB_NMAP_BIN=
source "{ROOT / 'run_enumeration.sh'}"
VENV_PY="{import_runner}"
TARGET_WORK_DIR="{work}"
WEB_EMAILS_FILE="{web_emails}"
EMAIL_TOOL_STEPS=1
ORIGINAL_TARGET_COUNT=1
progress_init
MAX_DEPTH=3
MAX_PAGES=10
THREADS=2
DELAY=0
run_web_checker 127.0.0.1
"""
            result = subprocess.run(
                ["bash", "-c", script],
                capture_output=True,
                text=True,
                timeout=30,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                web_emails.read_text(encoding="utf-8"),
                "contact@example.test\nroot@example.test\nteam@example.test\n",
            )
            endpoints = (work / "web_crawl_endpoints.txt").read_text(
                encoding="utf-8"
            )
            self.assertIn(f"http://127.0.0.1:{port}\n", endpoints)
            progress_files = list(tmp.glob(".emailgrab.*.progress"))
            self.assertEqual(len(progress_files), 1)
            self.assertEqual(progress_files[0].read_text(), "95")
            endpoint_status = json.loads((work / "web_endpoints/status.json").read_text())
            self.assertEqual(endpoint_status["target"], "127.0.0.1")
            self.assertEqual(endpoint_status["endpoint_percent"], 100)
            self.assertEqual(endpoint_status["scan_percent"], 90.25)
            self.assertIn("90.25%", result.stdout)
            self.assertNotIn("100.0%", result.stdout)

    def test_automatic_email_list_contains_only_sorted_unique_emails(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            root_emails = tmp / "root-emails.txt"
            subdomain_emails = tmp / "subdomain-emails.txt"
            root_emails.write_text(
                "zeta@website.com\nalpha@website.com\n",
                encoding="utf-8",
            )
            subdomain_emails.write_text(
                "support@website.com\nalpha@website.com\n",
                encoding="utf-8",
            )
            output = tmp / "website.com.emails.txt"
            output.write_text("stale@website.com\n", encoding="utf-8")

            script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
VENV_PY="{sys.executable}"
ORIGINAL_TARGETS=("https://Website.com:8443/contact")
ORIGINAL_TARGET_COUNT=1
AUTOMATIC_EMAIL_LIST_DIR="{tmp / 'accumulators'}"
initialize_automatic_email_lists
TARGET_MERGED_EMAILS_FILE="{root_emails}"
accumulate_target_emails "https://Website.com:8443/contact"
TARGET_MERGED_EMAILS_FILE="{subdomain_emails}"
accumulate_target_emails "api.website.com"
write_automatic_email_lists
"""
            subprocess.run(
                ["bash", "-lc", script],
                cwd=tmpdir,
                check=True,
                capture_output=True,
                text=True,
            )

            self.assertEqual(
                output.read_text(encoding="utf-8"),
                "alpha@website.com\nsupport@website.com\nzeta@website.com\n",
            )
            self.assertFalse((tmp / "api.website.com.emails.txt").exists())

    def test_automatic_email_lists_are_scoped_per_original_target(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            one_root = tmp / "one-root.txt"
            one_subdomain = tmp / "one-subdomain.txt"
            two_root = tmp / "two-root.txt"
            one_root.write_text("root@one.test\n", encoding="utf-8")
            one_subdomain.write_text("api@one.test\n", encoding="utf-8")
            two_root.write_text("root@two.test\n", encoding="utf-8")

            script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
VENV_PY="{sys.executable}"
ORIGINAL_TARGETS=("one.test" "two.test")
ORIGINAL_TARGET_COUNT=2
AUTOMATIC_EMAIL_LIST_DIR="{tmp / 'accumulators'}"
initialize_automatic_email_lists
TARGET_MERGED_EMAILS_FILE="{one_root}"
accumulate_target_emails "one.test"
TARGET_MERGED_EMAILS_FILE="{one_subdomain}"
accumulate_target_emails "api.one.test"
TARGET_MERGED_EMAILS_FILE="{two_root}"
accumulate_target_emails "two.test"
write_automatic_email_lists
"""
            subprocess.run(
                ["bash", "-lc", script],
                cwd=tmpdir,
                check=True,
                capture_output=True,
                text=True,
            )

            self.assertEqual(
                (tmp / "one.test.emails.txt").read_text(encoding="utf-8"),
                "api@one.test\nroot@one.test\n",
            )
            self.assertEqual(
                (tmp / "two.test.emails.txt").read_text(encoding="utf-8"),
                "root@two.test\n",
            )

    def test_automatic_email_list_is_created_empty_when_no_emails_are_found(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            empty_emails = tmp / "empty.txt"
            empty_emails.write_text("", encoding="utf-8")
            output = tmp / "website.com.emails.txt"
            output.write_text("stale@website.com\n", encoding="utf-8")

            script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
VENV_PY="{sys.executable}"
ORIGINAL_TARGETS=("website.com")
ORIGINAL_TARGET_COUNT=1
AUTOMATIC_EMAIL_LIST_DIR="{tmp / 'accumulators'}"
initialize_automatic_email_lists
TARGET_MERGED_EMAILS_FILE="{empty_emails}"
accumulate_target_emails "website.com"
write_automatic_email_lists
"""
            subprocess.run(
                ["bash", "-lc", script],
                cwd=tmpdir,
                check=True,
                capture_output=True,
                text=True,
            )

            self.assertEqual(output.read_text(encoding="utf-8"), "")

    def test_explicit_output_cannot_collide_with_automatic_email_list(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
ORIGINAL_TARGETS=("website.com")
ORIGINAL_TARGET_COUNT=1
OUTPUT_FILE="./website.com.emails.txt"
validate_explicit_output_collision
"""
            result = subprocess.run(
                ["bash", "-lc", script],
                cwd=tmpdir,
                capture_output=True,
                text=True,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("automatic email list", result.stdout)

    def test_crawler_workers_do_not_duplicate_urls(self):
        with LocalServer() as server:
            checker = EmailChecker(
                max_depth=3,
                max_pages=10,
                threads=4,
                delay=0,
                respect_robots=False,
            )
            results = checker.crawl_website(server.url)

        self.assertEqual(results["stats"]["pages_crawled"], 3)
        self.assertEqual(len(results["visited_urls"]), 3)
        self.assertEqual(
            results["emails"],
            ["contact@example.test", "root@example.test", "team@example.test"],
        )

    def test_crawler_respects_max_pages_with_threads(self):
        with LocalServer() as server:
            checker = EmailChecker(
                max_depth=3,
                max_pages=1,
                threads=4,
                delay=0,
                respect_robots=False,
            )
            results = checker.crawl_website(server.url)

        self.assertEqual(results["stats"]["pages_crawled"], 1)

    def test_crawler_retries_self_signed_https_without_verification(self):
        checker = EmailChecker(
            max_depth=0,
            max_pages=1,
            threads=1,
            delay=0,
            respect_robots=False,
        )
        fake_session = FakeTLSPageSession()
        checker.session = fake_session

        emails, _ = checker.crawl_page("https://admin.example.test:8443/")

        self.assertEqual(fake_session.verify_values, [True, False])
        self.assertEqual(emails, {"search@example.test"})
        self.assertIn("admin.example.test:8443", checker.insecure_tls_hosts)

    def test_search_tls_verification_defaults_to_enabled(self):
        checker = SearchEmailChecker(delay=0, timeout=1)
        fake_session = FakeSession()
        checker.session = fake_session

        checker.search_engine("example.test", "duckduckgo")

        self.assertEqual(fake_session.verify_values, [True])

    def test_search_insecure_disables_tls_verification(self):
        checker = SearchEmailChecker(delay=0, timeout=1, insecure=True)
        fake_session = FakeSession()
        checker.session = fake_session

        checker.search_engine("example.test", "duckduckgo")

        self.assertEqual(fake_session.verify_values, [False])

    def test_merger_ignores_headers_and_tracks_sources(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir) / "first.txt"
            second = Path(tmpdir) / "second.csv"
            first.write_text(
                "# Copyright info@andreabodei.com\n"
                "alpha@example.test\n"
                "1. beta@example.test\n",
                encoding="utf-8",
            )
            second.write_text(
                "Email,Source\n"
                "alpha@example.test,Search\n"
                "gamma@example.test,Search\n",
                encoding="utf-8",
            )

            self.assertEqual(
                extract_emails(first),
                {"alpha@example.test", "beta@example.test"},
            )
            source_map, total = merge_sources(
                [("First", first), ("Second", second)]
            )

        self.assertEqual(total, 4)
        self.assertEqual(source_map["alpha@example.test"], ["First", "Second"])
        self.assertEqual(source_map["beta@example.test"], ["First"])
        self.assertEqual(source_map["gamma@example.test"], ["Second"])

    def test_merger_keeps_addresses_containing_copyright(self):
        # In these files the line IS the address, so the banner guard must not
        # match on substring alone: GitHub's published DMCA contact and the
        # BBC's used to be found by a collector and then dropped at merge,
        # appearing in no output and in no count.
        with tempfile.TemporaryDirectory() as tmpdir:
            source = Path(tmpdir) / "found.txt"
            source.write_text(
                "# Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com\n"
                "Copyright (c) 2026 Example Ltd, all rights reserved\n"
                "copyright@github.com\n"
                "dmca-copyright@bbc.co.uk\n"
                "1. copyright@example.test\n"
                "plain@example.test\n",
                encoding="utf-8",
            )

            self.assertEqual(
                extract_emails(source),
                {
                    "copyright@github.com",
                    "dmca-copyright@bbc.co.uk",
                    "copyright@example.test",
                    "plain@example.test",
                },
            )

    def test_merger_keeps_idn_and_punycode_addresses(self):
        # The collectors can report IDN addresses now; the merge step must not
        # throw them away again.
        with tempfile.TemporaryDirectory() as tmpdir:
            source = Path(tmpdir) / "found.txt"
            source.write_text(
                "kontakt@münchen.de\ninfo@example.xn--p1ai\n",
                encoding="utf-8",
            )

            self.assertEqual(
                extract_emails(source),
                {"kontakt@münchen.de", "info@example.xn--p1ai"},
            )

    def test_merger_preserves_target_prefixed_sources(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir) / "first.txt"
            second = Path(tmpdir) / "second.txt"
            first.write_text("shared@example.test\nfirst@example.test\n", encoding="utf-8")
            second.write_text("shared@example.test\nsecond@example.test\n", encoding="utf-8")

            source_map, total = merge_sources(
                [
                    ("one.example/Web", first),
                    ("two.example/GitHub", second),
                ]
            )

        self.assertEqual(total, 4)
        self.assertEqual(
            source_map["shared@example.test"],
            ["one.example/Web", "two.example/GitHub"],
        )
        self.assertEqual(source_map["first@example.test"], ["one.example/Web"])
        self.assertEqual(source_map["second@example.test"], ["two.example/GitHub"])

    def test_github_checker_filters_to_target_domain(self):
        checker = GitHubEmailChecker("example.test")

        checker.extract_emails(
            "Owner: Admin@Example.Test, team@sub.example.test, "
            "noise@example.org, invalid@example.test.evil",
            "unit-fixture",
        )

        self.assertEqual(
            checker.emails,
            {"admin@example.test", "team@sub.example.test"},
        )
        self.assertEqual(checker.email_sources["admin@example.test"], {"unit-fixture"})

    def test_subdomain_parser_extracts_text_output(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "subdomains.txt"
            output.write_text(
                "# Subdomain Enumeration Results for example.test\n"
                "# Total unique subdomains found: 3\n\n"
                "www.example.test\n"
                "admin.example.test\n"
                "example.test\n"
                "noise.example.org\n",
                encoding="utf-8",
            )

            self.assertEqual(
                parse_file(output, "example.test"),
                {"www.example.test", "admin.example.test"},
            )

    def test_subdomain_parser_extracts_json_output(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "subdomains.json"
            output.write_text(
                '{"unique_subdomains": ["api.example.test", "example.test"], '
                '"results_by_tool": {"subfinder": ["dev.example.test"]}}',
                encoding="utf-8",
            )

            self.assertEqual(
                parse_file(output, "example.test"),
                {"api.example.test", "dev.example.test"},
            )

    def test_subdomain_targets_use_limited_default_tool_scope(self):
        script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
ORIGINAL_TARGETS=("example.test")
RUN_MAIL=true
RUN_WEB=true
RUN_WHOIS=true
RUN_SEARCH=true
RUN_GPG=true
RUN_WEBFINDER=true
RUN_GITHUB=true
RUN_EMAILHARVESTER=true
RUN_THEHARVESTER=true

echo "original_steps=$(target_tool_step_count example.test)"
echo "subdomain_steps=$(target_tool_step_count www.example.test)"
if should_run_tool_for_target www.example.test web; then
    echo "subdomain_web=yes"
else
    echo "subdomain_web=no"
fi
if should_run_tool_for_target www.example.test search; then
    echo "subdomain_search=yes"
else
    echo "subdomain_search=no"
fi
echo "subdomain_tools=$(selected_subdomain_tools_display)"
"""
        result = subprocess.run(
            ["bash", "-lc", script],
            check=True,
            capture_output=True,
            text=True,
        )

        values = dict(line.split("=", 1) for line in result.stdout.splitlines())
        self.assertEqual(values["original_steps"], "9")
        self.assertEqual(values["subdomain_steps"], "3")
        self.assertEqual(values["subdomain_web"], "yes")
        self.assertEqual(values["subdomain_search"], "no")
        self.assertEqual(values["subdomain_tools"], "web,whois,webfinder")

    def test_full_mode_runs_every_enabled_email_tool_on_subdomains(self):
        script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
FULL_MODE=true
ORIGINAL_TARGETS=("example.test")
RUN_MAIL=true
RUN_WEB=true
RUN_WHOIS=true
RUN_SEARCH=true
RUN_GPG=true
RUN_WEBFINDER=true
RUN_GITHUB=true
RUN_EMAILHARVESTER=true
RUN_THEHARVESTER=true

echo "subdomain_steps=$(target_tool_step_count admin.example.test)"
if should_run_tool_for_target admin.example.test search; then
    echo "subdomain_search=yes"
else
    echo "subdomain_search=no"
fi
echo "subdomain_tools=$(selected_subdomain_tools_display)"
"""
        result = subprocess.run(
            ["bash", "-c", script],
            check=True,
            capture_output=True,
            text=True,
        )

        values = dict(line.split("=", 1) for line in result.stdout.splitlines())
        self.assertEqual(values["subdomain_steps"], "9")
        self.assertEqual(values["subdomain_search"], "yes")
        self.assertEqual(
            values["subdomain_tools"],
            "mail,web,whois,search,gpg,webfinder,github,emailharvester,theharvester",
        )

    def test_full_mode_reuses_domainscan_report_and_keeps_original_first(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            report = tmp / "example.test.domains.json"
            report.write_text(
                json.dumps(
                    {
                        "domain": "example.test",
                        "statistics": {},
                        "results_by_tool": {"fixture": ["subdir.example.test"]},
                        "unique_subdomains": [
                            "subdir.example.test",
                            "admin.example.test",
                        ],
                    }
                ),
                encoding="utf-8",
            )
            scanner_marker = tmp / "domainscan-ran"
            fake_domainscan = tmp / "domainscan"
            fake_domainscan.write_text(
                f"#!/bin/sh\nprintf ran > '{scanner_marker}'\n",
                encoding="utf-8",
            )
            fake_domainscan.chmod(0o755)
            work = tmp / "work"
            work.mkdir()

            script = f"""
export EMAILGRAB_SOURCE_ONLY=true
export EMAILGRAB_INVOCATION_DIR="{tmp}"
export EMAILGRAB_DOMAINSCAN_BIN="{fake_domainscan}"
export EMAILGRAB_SUBDOMAIN_BIN=
source "{ROOT / 'run_enumeration.sh'}"
VENV_PY="{sys.executable}"
TEMP_DIR="{work}"
EMAIL_SCAN_TARGETS_FILE="$TEMP_DIR/targets.txt"
DISCOVERED_SUBDOMAINS_FILE="$TEMP_DIR/discovered.txt"
SUBDOMAIN_SUMMARY_FILE="$TEMP_DIR/summary.tsv"
ORIGINAL_TARGETS=("example.test")
RUN_SUBDOMAINS=true
FULL_MODE=true
SILENT=false
progress_update() {{ :; }}
expand_targets_with_subdomains
printf 'target=%s\n' "${{TARGETS[@]}}"
"""
            result = subprocess.run(
                ["bash", "-c", script],
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(scanner_marker.exists())
            targets = [
                line.split("=", 1)[1]
                for line in result.stdout.splitlines()
                if line.startswith("target=")
            ]
            self.assertEqual(
                targets,
                ["example.test", "admin.example.test", "subdir.example.test"],
            )

    def test_full_mode_domainscan_creates_reusable_json_and_txt_reports(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            scanner_marker = tmp / "domainscan-ran"
            fake_domainscan = tmp / "domainscan"
            fake_domainscan.write_text(
                "#!/bin/sh\n"
                "domain=$1\n"
                "shift\n"
                "txt=\n"
                "json=\n"
                "while [ \"$#\" -gt 0 ]; do\n"
                "  case \"$1\" in\n"
                "    --txt) txt=$2; shift 2 ;;\n"
                "    --json) json=$2; shift 2 ;;\n"
                "    *) shift ;;\n"
                "  esac\n"
                "done\n"
                f"printf ran > '{scanner_marker}'\n"
                "printf '# Subdomain Enumeration Results for %s\\n"
                "# Generated on: fixture\\n# Copyright fixture\\n"
                "# Total unique subdomains found: 2\\n\\n"
                "admin.%s\\nsubdir.%s\\n' \"$domain\" \"$domain\" \"$domain\" > \"$txt\"\n"
                "printf '{\"domain\":\"%s\",\"statistics\":{},"
                "\"results_by_tool\":{},\"unique_subdomains\":["
                "\"admin.%s\",\"subdir.%s\"]}\\n' "
                "\"$domain\" \"$domain\" \"$domain\" > \"$json\"\n",
                encoding="utf-8",
            )
            fake_domainscan.chmod(0o755)
            work = tmp / "work"
            work.mkdir()

            script = f"""
export EMAILGRAB_SOURCE_ONLY=true
export EMAILGRAB_INVOCATION_DIR="{tmp}"
export EMAILGRAB_DOMAINSCAN_BIN="{fake_domainscan}"
export EMAILGRAB_SUBDOMAIN_BIN=
source "{ROOT / 'run_enumeration.sh'}"
VENV_PY="{sys.executable}"
TEMP_DIR="{work}"
EMAIL_SCAN_TARGETS_FILE="$TEMP_DIR/targets.txt"
DISCOVERED_SUBDOMAINS_FILE="$TEMP_DIR/discovered.txt"
SUBDOMAIN_SUMMARY_FILE="$TEMP_DIR/summary.tsv"
ORIGINAL_TARGETS=("example.test")
RUN_SUBDOMAINS=true
FULL_MODE=true
SILENT=false
progress_update() {{ :; }}
expand_targets_with_subdomains
"""
            result = subprocess.run(
                ["bash", "-c", script],
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(scanner_marker.exists())
            self.assertTrue((tmp / "example.test.domains.txt").exists())
            self.assertTrue((tmp / "example.test.domains.json").exists())
            self.assertEqual(
                (work / "targets.txt").read_text(encoding="utf-8").splitlines(),
                ["example.test", "admin.example.test", "subdir.example.test"],
            )

    def test_subdomain_expansion_uses_stable_prefixed_original_sources(self):
        script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
RUN_SUBDOMAINS=true
ORIGINAL_TARGETS=("example.test")
TARGETS=("example.test")
TARGET_COUNT=1
prepare_target_workspace example.test 1
echo "work_dir=$TARGET_WORK_DIR"
echo "source_label=$(source_label_for_target example.test Web)"
"""
        result = subprocess.run(
            ["bash", "-lc", script],
            check=True,
            capture_output=True,
            text=True,
        )

        values = dict(line.split("=", 1) for line in result.stdout.splitlines())
        self.assertTrue(values["work_dir"].endswith("/target_1_example.test"))
        self.assertEqual(values["source_label"], "example.test/Web")

    def test_second_pass_counts_only_discovered_subdomains(self):
        script = f"""
EMAILGRAB_SOURCE_ONLY=true source "{ROOT / 'run_enumeration.sh'}"
ORIGINAL_TARGETS=("example.test")
TARGETS=("example.test" "www.example.test" "api.example.test")
RUN_MAIL=true
RUN_WEB=true
RUN_WHOIS=true
RUN_SEARCH=true
RUN_GPG=true
RUN_WEBFINDER=true
RUN_GITHUB=true
RUN_EMAILHARVESTER=true
RUN_THEHARVESTER=true

echo "all_steps=$(total_target_tool_steps)"
echo "new_subdomain_steps=$(total_new_subdomain_tool_steps)"
"""
        result = subprocess.run(
            ["bash", "-lc", script],
            check=True,
            capture_output=True,
            text=True,
        )

        values = dict(line.split("=", 1) for line in result.stdout.splitlines())
        self.assertEqual(values["all_steps"], "15")
        self.assertEqual(values["new_subdomain_steps"], "6")


if __name__ == "__main__":
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
