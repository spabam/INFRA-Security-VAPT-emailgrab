#!/usr/bin/env python3
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
"""Ensure both real pipe readers finish before the scanner process exits."""
from pathlib import Path
import os
import re
import shlex
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]


def function(source, name):
    return re.search(r'^' + re.escape(name) + r'\(\) \{\n.*?^\}',
                     source, re.M | re.S).group()


class LogLifecycleCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='infra-email-tee-compat.')
        self.base = Path(self.temp.name)
        self.original = (ROOT / 'run_enumeration.sh').read_bytes()
        self.runtime = self.base / 'run_enumeration.sh'
        self.runtime.write_bytes(self.original)
        self.patch = re.search(
            r'^patch_emailgrab_log_lifecycle_compat\(\) \{\n.*?^PY_EMAILGRAB_LOG_LIFECYCLE\n\}',
            (ROOT / 'installer.sh').read_text(), re.M | re.S,
        ).group()
        self.apply_patch()
        self.source = self.runtime.read_text()
        self.bin = self.base / 'bin'
        self.bin.mkdir()
        shim = self.bin / 'tee'
        shim.write_text('''#!/usr/bin/python3
import os,sys,time
from pathlib import Path
data=sys.stdin.buffer.read()
time.sleep(0.25)
with open(sys.argv[-1],'ab',buffering=0) as handle:handle.write(data)
sys.stdout.buffer.write(data);sys.stdout.buffer.flush()
stream='stderr' if b'stderr-end' in data else 'stdout'
Path(os.environ['TEE_MARKERS'],stream).write_text('flushed')
raise SystemExit(23 if os.environ.get('TEE_FAIL_STREAM')==stream else 0)
''')
        shim.chmod(0o755)

    def tearDown(self):
        self.temp.cleanup()

    def apply_patch(self):
        result = subprocess.run(['/bin/bash', '-c', self.patch +
            '\npatch_emailgrab_log_lifecycle_compat ' + shlex.quote(str(self.runtime))],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        subprocess.run(['/bin/bash', '-n', str(self.runtime)], check=True)

    def run_case(self, original_status=0, failing_stream=''):
        markers = self.base / ('markers-' + str(original_status) + failing_stream)
        markers.mkdir()
        logfile = self.base / 'runtime.log'
        body = '\n'.join(function(self.source, name) for name in
                         ['initialize_runtime_log', 'finish_runtime_log', 'cleanup'])
        body += '''
EMAILGRAB_LOG_INITIALIZED=false
EMAILGRAB_SAVED_STDOUT=""
EMAILGRAB_SAVED_STDERR=""
EMAILGRAB_STDOUT_TEE_PID=""
EMAILGRAB_STDERR_TEE_PID=""
WEB_ENDPOINT_PID=""
TEMP_DIR="/nonexistent-owned-email-tee-fixture"
'''
        body += 'EMAILGRAB_PROGRESS_FILE=' + shlex.quote(str(self.base/'progress')) + '\n'
        body += 'EMAILGRAB_LOG_FILE=' + shlex.quote(str(logfile)) + '\n'
        body += 'trap cleanup EXIT\ninitialize_runtime_log\n'
        body += "printf 'stdout-end\\n'\nprintf 'stderr-end\\n' >&2\n"
        body += 'exit ' + str(original_status) + '\n'
        env = dict(os.environ, PATH=str(self.bin) + ':/usr/bin:/bin',
                   TEE_MARKERS=str(markers), TEE_FAIL_STREAM=failing_stream)
        started = time.monotonic()
        result = subprocess.run(['/bin/bash', '-u', '-c', body], env=env,
                                capture_output=True, text=True, timeout=5)
        elapsed = time.monotonic() - started
        return result, elapsed, logfile, markers

    def test_both_delayed_streams_are_drained_before_success(self):
        result, elapsed, logfile, markers = self.run_case()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertGreaterEqual(elapsed, 0.23)
        self.assertIn('stdout-end', result.stdout)
        self.assertIn('stderr-end', result.stderr)
        self.assertEqual(set(logfile.read_text().splitlines()), {'stdout-end', 'stderr-end'})
        self.assertTrue((markers/'stdout').exists())
        self.assertTrue((markers/'stderr').exists())

    def test_either_logger_failure_changes_a_success_exit_to_failure(self):
        for stream in ['stdout', 'stderr']:
            with self.subTest(stream=stream):
                result, _elapsed, _logfile, markers = self.run_case(failing_stream=stream)
                self.assertEqual(result.returncode, 23, result.stderr)
                self.assertIn('runtime log writer failed (exit 23)', result.stderr)
                self.assertEqual(len(list(markers.iterdir())), 2)

    def test_original_scan_failure_is_preserved_when_logger_also_fails(self):
        result, _elapsed, _logfile, markers = self.run_case(17, 'stderr')
        self.assertEqual(result.returncode, 17, result.stderr)
        self.assertEqual(len(list(markers.iterdir())), 2)

    def test_staged_patch_is_idempotent_and_checkout_is_unchanged(self):
        first = self.runtime.read_bytes()
        self.apply_patch()
        self.assertEqual(self.runtime.read_bytes(), first)
        self.assertEqual((ROOT/'run_enumeration.sh').read_bytes(), self.original)


if __name__ == '__main__':
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
