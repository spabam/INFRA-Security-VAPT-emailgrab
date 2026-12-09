#!/usr/bin/env python3
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
# See PROJECT_NOTICE.md; applicable licenses and upstream notices remain authoritative.
"""Run a bounded pool of endpoint crawlers and merge their isolated outputs."""

import argparse
from collections import deque
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import signal
import subprocess  # nosec B404 -- subprocess runs fixed argument lists without a shell; see the calls below
import sys
import tempfile
import time

import emailgrab_common as common
from email_result_merger import cmd_merge


@dataclass
class Endpoint:
    index: int
    url: str
    attempt: int = 0
    process: object = None
    started: float = 0
    timed_out: bool = False
    kill_at: float = 0

    @property
    def stem(self):
        return "endpoint_{:03d}".format(self.index)


def positive_integer(value):
    if not value.isdecimal() or int(value) < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return int(value)


def nonnegative_seconds(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("must be a finite nonnegative number")
    return number


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoints", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--output-emails", required=True)
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--checker", default=str(Path(__file__).with_name("email_checker.py")))
    parser.add_argument("--workers", type=positive_integer, default=10)
    parser.add_argument("--timeout", type=nonnegative_seconds, default=600)
    parser.add_argument("--kill-grace", type=nonnegative_seconds, default=15)
    parser.add_argument("--max-depth", default="3")
    parser.add_argument("--max-pages", default="20")
    parser.add_argument("--threads", default="3")
    parser.add_argument("--delay", default="1.0")
    parser.add_argument("--tor", action="store_true")
    parser.add_argument("--target", default="")
    parser.add_argument("--progress-file", type=Path)
    # The parent freezes this collector's slice of the scan's progress budget.
    # Values are hundredths of a percentage point (9500 = 95%).
    parser.add_argument("--progress-start", type=int, default=0)
    parser.add_argument("--progress-end", type=int, default=0)
    parser.add_argument("--no-progress-bar", action="store_true")
    return parser


def signal_group(process, sig):
    # Each crawler owns a session, including torproxy and any descendants.
    try:
        os.killpg(process.pid, sig)
    except ProcessLookupError:
        pass


def start_endpoint(job, args):
    job.attempt += 1
    job.timed_out = False
    output = args.output_dir / (job.stem + "_emails.txt")
    # Keep filenames and retry behavior compatible with the serial runner.
    for path in (output, output.with_suffix(".json")):
        if path.exists():
            path.unlink()
    suffix = "_retry.log" if job.attempt == 2 else ".log"
    command = [
        args.python, args.checker, job.url,
        "--max-depth", args.max_depth, "--max-pages", args.max_pages,
        "--threads", args.threads, "--delay", args.delay,
        "--output", str(output), "--format", "txt",
    ]
    if args.tor:
        command.insert(0, "torproxy")
    with (args.output_dir / (job.stem + suffix)).open("wb") as log:
        # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit -- argv list of the module's own checker script without a shell
        job.process = subprocess.Popen(  # nosec B603 -- argv list of the module's own checker script, no shell; the URL is one operand built by web_service_discovery
            command, stdin=subprocess.DEVNULL, stdout=log,
            stderr=subprocess.STDOUT, start_new_session=True,
        )
    job.started = time.monotonic()


def stop_endpoints(active, grace):
    processes = [job.process for job in active if job.process is not None]
    for process in processes:
        signal_group(process, signal.SIGTERM)
    deadline = time.monotonic() + grace
    while any(process.poll() is None for process in processes):
        if time.monotonic() >= deadline:
            break
        time.sleep(0.05)  # nosemgrep: python.lang.best-practice.arbitrary-sleep -- poll interval while child processes exit
    for process in processes:
        # Also kill descendants whose immediate parent already exited.
        signal_group(process, signal.SIGKILL)
        process.wait()


def endpoint_percent(total, completed):
    return completed * 10000 // total / 100 if total else 100.0


def scan_progress_units(start, end, total, completed):
    return start + (end - start) * completed // total if total else end


class ProgressReporter:
    def __init__(self, args):
        self.args = args
        self.last_units = None

    def publish(self, total, completed):
        args = self.args
        if args.progress_file is None:
            return None
        units = scan_progress_units(args.progress_start, args.progress_end, total, completed)
        if self.last_units is not None:
            units = max(units, self.last_units)
        if units != self.last_units:
            percent = (str(units // 100) if units % 100 == 0 else
                       "{}.{:02d}".format(units // 100, units % 100))
            fd, temporary = tempfile.mkstemp(
                prefix=".emailgrab-progress.", dir=str(args.progress_file.parent)
            )
            try:
                with os.fdopen(fd, "w") as handle:
                    handle.write(percent)
                os.replace(temporary, args.progress_file)
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)
            if not args.no_progress_bar:
                filled = units * 32 // 10000
                display = percent if "." in percent else percent + ".0"
                prefix = "\r" if sys.stdout.isatty() else ""
                print("{}Progress: [{}{}] {:>5}%".format(
                    prefix, "#" * filled, "-" * (32 - filled), display), flush=True)
            self.last_units = units
        return units / 100


def publish_status(args, total, completed, failed, running, state, progress):
    percent = endpoint_percent(total, completed)
    scan_percent = progress.publish(total, completed)
    status = {
        "total": total, "completed": completed, "failed": failed,
        "running": running, "workers": args.workers, "state": state,
        "target": args.target, "endpoint_percent": percent,
        "scan_percent": scan_percent,
    }
    temporary = args.output_dir / ".status.json.tmp"
    temporary.write_text(json.dumps(status) + "\n", encoding="utf-8")
    temporary.replace(args.output_dir / "status.json")
    print(
        "Web endpoints: {}/{} completed ({} failed; {} running) — {:.2f}%{}".format(
            completed, total, failed, running, percent,
            " for " + args.target if args.target else "",
        ), flush=True,
    )


def merge_endpoints(jobs, args):
    # Pass sources in memory: thousands of endpoint paths can exceed ARG_MAX
    # if supplied as --source command-line arguments to the merger.
    cmd_merge(argparse.Namespace(
        source=[
            ("Endpoint{}".format(job.index),
             args.output_dir / (job.stem + "_emails.txt"))
            for job in jobs
        ],
        output_emails=args.output_emails,
        output_sources=str(args.output_dir / "email_sources.json"),
        summary=str(args.output_dir / "merge_summary.env"),
    ))


def run_endpoints(args):
    jobs = [Endpoint(index, url) for index, url in enumerate(
        (line.strip() for line in args.endpoints.read_text(encoding="utf-8").splitlines()
         if line.strip()), 1
    )]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    pending = deque(jobs)
    active = []
    completed = failed = 0
    progress = ProgressReporter(args)
    interrupted = []
    previous_handlers = {}

    def on_signal(signum, _frame):
        interrupted.append(signum)

    for sig in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[sig] = signal.signal(sig, on_signal)
    try:
        last_status = None
        while pending or active:
            if interrupted:
                break
            while pending and len(active) < args.workers and not interrupted:
                job = pending.popleft()
                active.append(job)
                start_endpoint(job, args)

            for job in active[:]:
                now = time.monotonic()
                code = job.process.poll()
                if code is None and args.timeout and not job.timed_out:
                    if now - job.started >= args.timeout:
                        job.timed_out = True
                        job.kill_at = now + args.kill_grace
                        signal_group(job.process, signal.SIGTERM)
                        print("Web checker {} exceeded the {}s tool timeout".format(
                            job.url, args.timeout), file=sys.stderr, flush=True)
                if job.timed_out and (code is not None or now >= job.kill_at):
                    signal_group(job.process, signal.SIGKILL)
                    job.process.wait()
                    code = 124
                if code is None:
                    continue
                if code != 0 and job.attempt == 1 and not interrupted:
                    print("Web checker failed for {} (exit code {}); retrying once...".format(
                        job.url, code), file=sys.stderr, flush=True)
                    start_endpoint(job, args)
                    continue
                completed += 1
                failed += int(code != 0)
                active.remove(job)
                if code != 0:
                    print("Web checker failed for {} after two attempts (exit code {})".format(
                        job.url, code), file=sys.stderr, flush=True)

            current_status = (completed, failed, len(active))
            if current_status != last_status:
                publish_status(args, len(jobs), *current_status, "running", progress)
                last_status = current_status
            if pending or active:
                time.sleep(0.05)  # nosemgrep: python.lang.best-practice.arbitrary-sleep -- poll interval of the job scheduler loop

        if interrupted:
            stop_endpoints(active, args.kill_grace)
            active.clear()
        # Merge on cancellation too, preserving already collected results.
        merge_endpoints(jobs, args)
        state = "interrupted" if interrupted else "completed"
        publish_status(args, len(jobs), completed, failed, 0, state, progress)
        return 128 + interrupted[0] if interrupted else 0
    finally:
        stop_endpoints(active, args.kill_grace)
        for sig, handler in previous_handlers.items():
            signal.signal(sig, handler)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not 0 <= args.progress_start <= args.progress_end <= 9500:
        parser.error("progress range must satisfy 0 <= start <= end <= 9500")
    try:
        return run_endpoints(args)
    except (OSError, ValueError) as exc:
        print("Web endpoint runner: {}".format(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main() if common.require_dispatched_aiuser("web_endpoint_runner.py") else 77)
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
