#!/usr/bin/env python3
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
"""Offline process-level tests for bounded endpoint crawling."""

import json
import argparse
import contextlib
import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import web_endpoint_runner as runner  # noqa: E402


FIXTURE = r'''
import json, os, signal, subprocess, sys, time
from pathlib import Path

name = sys.argv[1]
output = Path(sys.argv[sys.argv.index('--output') + 1])
base = output.parent.parent
config = json.loads((base / 'config.json').read_text()).get(name, {})
marker = base / (name + '.attempts')
attempt = int(marker.read_text()) + 1 if marker.exists() else 1
marker.write_text(str(attempt))

def event(kind):
    fd = os.open(base / 'events.jsonl', os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    os.write(fd, (json.dumps([kind, name, attempt, time.monotonic()]) + '\n').encode())
    os.close(fd)

event('start')
if config.get('hang'):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child = subprocess.Popen([sys.executable, '-c',
        'import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(60)'])
    (base / ('pids-' + name + '-' + str(attempt))).write_text(str(os.getpid()) + ' ' + str(child.pid))
    while True:
        time.sleep(1)
time.sleep(config.get('delay', 0.1))
emails = ['shared@example.test', name + '@example.test']
output.write_text('\n'.join(emails) + '\n')
output.with_suffix('.json').write_text(json.dumps({'emails': emails}))
event('end')
sys.exit(1 if config.get('fail') or (config.get('retry') and attempt == 1) else 0)
'''


class WebEndpointRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="endpoint pool ")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.checker = self.base / "fake checker.py"
        self.checker.write_text(FIXTURE)
        self.adapter = self.base / "import runner"
        self.adapter.write_text(
            "#!{}\nimport sys\nsys.path.insert(0, {!r})\n"
            "import web_endpoint_runner\n"
            "sys.exit(web_endpoint_runner.main())\n".format(sys.executable, str(SCRIPTS))
        )
        self.adapter.chmod(0o755)

    def command(self, names, config=None, workers=2, timeout=5):
        (self.base / "config.json").write_text(json.dumps(config or {}))
        (self.base / "endpoints.txt").write_text("\n".join(names) + "\n")
        return [
            sys.executable, str(self.adapter), "--endpoints", str(self.base / "endpoints.txt"),
            "--output-dir", str(self.base / "outputs"),
            "--output-emails", str(self.base / "merged.txt"),
            "--python", sys.executable, "--checker", str(self.checker),
            "--workers", str(workers), "--timeout", str(timeout), "--kill-grace", "0.1",
        ]

    def run_pool(self, *args, **kwargs):
        result = subprocess.run(self.command(*args, **kwargs), capture_output=True,
                                text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def events(self):
        return [json.loads(line) for line in (self.base / "events.jsonl").read_text().splitlines()]

    def status(self):
        return json.loads((self.base / "outputs/status.json").read_text())

    def assert_processes_stopped(self):
        for p in self.base.glob("pids-*"):
            for pid in p.read_text().split():
                status = Path("/proc") / pid / "status"
                # A grandchild may briefly await reaping by init.
                self.assertTrue(not status.exists() or "State:\tZ" in status.read_text(), pid)

    def test_pool_overlaps_obeys_limit_and_refills_without_waiting_for_slow_first_job(self):
        names = ["slow", "fast", "third", "fourth", "fifth"]
        result = self.run_pool(names, {"slow": {"delay": 1.2}})
        events = self.events()
        active = peak = 0
        for kind, _name, _attempt, _at in events:
            active += 1 if kind == "start" else -1
            peak = max(peak, active)
        self.assertEqual(peak, 2)
        self.assertEqual(active, 0)
        times = {(kind, name): at for kind, name, _attempt, at in events}
        self.assertLess(times["start", "third"], times["end", "slow"])
        self.assertEqual(self.status()["completed"], 5)
        self.assertIn("5/5 completed (0 failed; 0 running)", result.stdout)
        self.assertEqual((self.base / "merged.txt").read_text().splitlines(),
                         sorted([n + "@example.test" for n in names] + ["shared@example.test"]))
        sources = json.loads((self.base / "outputs/email_sources.json").read_text())
        self.assertEqual(sources["shared@example.test"], ["Endpoint" + str(n) for n in range(1, 6)])
        for index in range(1, 6):
            output = self.base / "outputs" / ("endpoint_{:03d}_emails".format(index))
            self.assertTrue(output.with_suffix(".txt").exists())
            self.assertEqual(len(json.loads(output.with_suffix(".json").read_text())["emails"]), 2)

    def test_one_worker_is_serial(self):
        self.run_pool(["first", "second", "third"], workers=1)
        self.assertEqual([row[0] for row in self.events()], ["start", "end"] * 3)

    def test_retries_are_isolated_and_final_failures_keep_partial_results(self):
        self.run_pool(["good", "retry", "bad"],
                      {"retry": {"retry": True}, "bad": {"fail": True}})
        self.assertEqual((self.base / "good.attempts").read_text(), "1")
        self.assertEqual((self.base / "retry.attempts").read_text(), "2")
        self.assertEqual((self.base / "bad.attempts").read_text(), "2")
        self.assertEqual(self.status()["failed"], 1)
        self.assertIn("bad@example.test", (self.base / "merged.txt").read_text())
        self.assertTrue((self.base / "outputs/endpoint_002_retry.log").exists())
        self.assertFalse((self.base / "outputs/endpoint_001_retry.log").exists())

    def test_timeout_is_per_attempt_and_kills_descendants_without_blocking_other_jobs(self):
        result = self.run_pool(["hang", "good", "later"], {"hang": {"hang": True}}, timeout=0.5)
        self.assertEqual((self.base / "hang.attempts").read_text(), "2")
        self.assertEqual(self.status()["failed"], 1)
        self.assertEqual(self.status()["completed"], 3)
        self.assertIn("exceeded the 0.5s tool timeout", result.stderr)
        self.assertIn("later@example.test", (self.base / "merged.txt").read_text())
        self.assert_processes_stopped()

    def test_sigterm_stops_children_and_keeps_completed_results(self):
        command = self.command(["good", "hang", "alsohang", "queued"],
                               {"hang": {"hang": True}, "alsohang": {"hang": True}}, timeout=0)
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 5
            while len(list(self.base.glob("pids-*"))) < 2 and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertEqual(len(list(self.base.glob("pids-*"))), 2)
            process.send_signal(signal.SIGTERM)
            _stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 143, stderr)
            self.assertEqual(self.status()["state"], "interrupted")
            self.assertFalse((self.base / "queued.attempts").exists())
            self.assertIn("good@example.test", (self.base / "merged.txt").read_text())
            self.assert_processes_stopped()
        finally:
            if process.poll() is None:
                process.terminate()
                process.communicate(timeout=5)

    def test_empty_input_creates_empty_outputs(self):
        self.run_pool([])
        self.assertEqual((self.base / "merged.txt").read_text(), "")
        self.assertEqual(self.status()["total"], 0)
        self.assertEqual(json.loads((self.base / "outputs/email_sources.json").read_text()), {})

    def test_invalid_worker_values_rejected_before_starting(self):
        for value in ("0", "-1", "no", "1.5"):
            with self.subTest(value=value):
                result = subprocess.run(self.command(["never"], workers=value),
                                        capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, 2)
                self.assertFalse((self.base / "never.attempts").exists())

    def test_shell_rejects_invalid_or_missing_worker_count_before_discovery(self):
        for arguments in (["--endpoint-workers"], ["--endpoint-workers", "0"],
                          ["--endpoint-workers", "-2"], ["--endpoint-workers", "abc"]):
            with self.subTest(arguments=arguments):
                result = subprocess.run(
                    ["bash", "-c",
                     'export EMAILGRAB_SOURCE_ONLY=true; source "$1"; shift; main "$@"',
                     "worker-option-test", str(ROOT / "run_enumeration.sh"), *arguments],
                    capture_output=True, text=True, timeout=5,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("requires a positive integer", result.stdout)

    def test_merge_handles_more_source_paths_than_the_command_line_limit(self):
        directory = self.base / ("a" * 200) / ("b" * 200) / ("c" * 200)
        directory.mkdir(parents=True)
        jobs = [runner.Endpoint(index, "unused") for index in range(1, 12001)]
        self.assertGreater(sum(len(str(directory / (job.stem + "_emails.txt")))
                               for job in jobs), os.sysconf("SC_ARG_MAX"))
        (directory / "endpoint_001_emails.txt").write_text("kept@example.test\n")
        runner.merge_endpoints(jobs, argparse.Namespace(
            output_dir=directory, output_emails=str(self.base / "merged.txt")))
        self.assertEqual((self.base / "merged.txt").read_text(), "kept@example.test\n")
        self.assertEqual(json.loads((directory / "email_sources.json").read_text()),
                         {"kept@example.test": ["Endpoint1"]})

    def test_ten_workers_is_the_default_in_helper_and_shell(self):
        args = runner.build_parser().parse_args([
            "--endpoints", "unused", "--output-dir", "unused", "--output-emails", "unused",
        ])
        self.assertEqual(args.workers, 10)
        result = subprocess.run([
            "bash", "-c",
            'unset EMAILGRAB_ENDPOINT_WORKERS; export EMAILGRAB_SOURCE_ONLY=true; '
            'source "$1"; printf "%s" "$WEB_ENDPOINT_WORKERS"',
            "default-workers-test", str(ROOT / "run_enumeration.sh"),
        ], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "10")

    def test_fractional_progress_example_and_monotonic_private_file(self):
        self.assertEqual(runner.endpoint_percent(11998, 689), 5.74)
        self.assertEqual(runner.endpoint_percent(11998, 6892), 57.44)
        # A five-point collector starting at 80%: discovery ends at 80.50%,
        # and the endpoint portion ends at 84.75% before its final merge.
        args = runner.build_parser().parse_args([
            "--endpoints", "unused", "--output-dir", str(self.base),
            "--output-emails", "unused", "--progress-file", str(self.base / "scan.progress"),
            "--progress-start", "8050", "--progress-end", "8475", "--no-progress-bar",
        ])
        reporter = runner.ProgressReporter(args)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(reporter.publish(11998, 689), 80.74)
            self.assertEqual(reporter.publish(11998, 6892), 82.94)
            self.assertEqual(reporter.publish(11998, 1), 82.94)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(args.progress_file.read_text(), "82.94")
        self.assertEqual(args.progress_file.stat().st_mode & 0o777, 0o600)

    def test_live_progress_updates_before_pool_finishes_and_retry_counts_once(self):
        progress = self.base / "scan.progress"
        command = self.command(["retry", "slow"],
                               {"retry": {"retry": True, "delay": 0.35}, "slow": {"delay": 2}})
        command += ["--progress-file", str(progress), "--progress-start", "8050",
                    "--progress-end", "8475", "--target", "example.test", "--no-progress-bar"]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                marker = self.base / "retry.attempts"
                if marker.exists() and marker.read_text() == "2":
                    break
                time.sleep(0.02)
            self.assertEqual(marker.read_text(), "2")
            self.assertEqual(self.status()["completed"], 0)
            self.assertEqual(progress.read_text(), "80.50")
            while self.status()["completed"] == 0 and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertEqual(self.status()["completed"], 1)
            self.assertEqual(self.status()["endpoint_percent"], 50)
            self.assertEqual(self.status()["scan_percent"], 82.62)
            self.assertIsNone(process.poll())
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stderr)
            self.assertNotIn("Progress:", stdout)
            self.assertEqual(self.status()["target"], "example.test")
            self.assertEqual(self.status()["failed"], 0)
            self.assertEqual(progress.read_text(), "84.75")
        finally:
            if process.poll() is None:
                process.terminate()
                process.communicate(timeout=5)

    def test_progress_range_cannot_publish_full_scan_completion(self):
        for start, end in ((0, 10000), (9500, 9000), (-1, 5000)):
            with self.subTest(start=start, end=end):
                command = self.command(["never"])
                command += ["--progress-start", str(start), "--progress-end", str(end)]
                result = subprocess.run(command, capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, 2)
                self.assertFalse((self.base / "never.attempts").exists())


if __name__ == "__main__":
    unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
