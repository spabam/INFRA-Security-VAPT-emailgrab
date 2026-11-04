<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
# Endpoint concurrency and progress calculation

Copyrights to Andrea Bodei 2026–2036 www.andreabodei.com

The implementation replaces the web collector's single completion jump with
fractional progress and defaults to **10 concurrent endpoint crawlers**.
`--endpoint-workers` overrides the default; `--threads` still controls page
threads inside each endpoint. Endpoint scheduling, retries, timeouts, and
isolated TXT/JSON outputs remain independent of the progress calculation.

## Plan and implemented calculation

1. Keep the existing phase budgets. With subdomain discovery enabled, original
   collectors own 0–45%, discovery owns 45–55%, expanded collectors own 55–95%,
   and final reporting owns 95–100%. Without subdomain discovery, original
   collectors own 0–95%. Each enabled collector receives an equal share of its
   phase budget. Disabled collectors do not enter the denominator.
2. Freeze the expanded-collector denominator after subdomain discovery. This
   prevents newly discovered targets from lowering progress already earned.
3. Split each web collector's share into 10% for endpoint discovery, 85% for
   processing the discovered endpoints, and 5% for merging their outputs.
   Discovery receives its share when it finishes. Only terminal endpoints
   contribute to crawling progress: success or failure after the final retry.
   An active endpoint and its retry do not count as two units of work.
4. Let the endpoint scheduler update the private scan scalar while the parent
   waits. It is the sole writer during this interval. The parent takes over
   when the scheduler has exited, awards the completed merge share, and then
   marks the collector complete without adding its fractional share twice.
5. Use integer hundredths of a percentage point and atomic private-file
   replacement. Publish the same decimal value in the native 32-cell bar.
   Managed mode suppresses the bar but keeps updating the scalar and logs.
   Detailed endpoint status contains `target`, `completed`, `total`, `failed`,
   `running`, `endpoint_percent`, and `scan_percent`.
6. Cap collector progress at 95% of the scan. Only the parent can publish 100%,
   after final automatic TXT/JSON and requested combined reports succeed.
   Interrupted or crashed endpoint processing cannot publish overall 100%.

If `B` is scan progress before the web collector, `W` is its allocated share
in percentage points, `C` is the number of terminal endpoints and `N` is the
known endpoint total, then during crawling:

```text
endpoint percentage = 100 × C / N
scan percentage     = B + W × (0.10 + 0.85 × C / N)
after web merge     = B + W
```

Values are truncated to hundredths; integer arithmetic may introduce at most
one additional hundredth from rounding the collector's start/end boundaries.
Empty endpoint lists are handled without division and advance after their
empty result merge completes. Failures are counted as processed work and
reported separately; the percentage does not describe successful coverage.

For example, for a collector allocated 80–85% of the overall scan:

| Completed endpoints | Endpoint percentage | Overall scan percentage |
| --- | ---: | ---: |
| 0 / 11,998, after discovery | 0.00% | 80.50% |
| 689 / 11,998 | 5.74% | 80.74% |
| 6,892 / 11,998 | 57.44% | 82.94% |
| 11,998 / 11,998, before merge | 100.00% | 84.75% |
| After web result merge | 100.00% | 85.00% |

The example assumes a five-point collector allocation; it is not a measured
percentage for an existing live Consum scan. Scan percentages cover one
invocation: a target plus its subdomains for a single-target invocation, or
the combined phase budgets when several original targets are passed together.
Separate per-target processes each publish their own overall progress file.
The endpoint status is a snapshot of its web stage; the scan scalar continues
updating through later collectors and final export.

These are weighted work percentages, not an ETA. Endpoints have different
costs, and timeouts can make an individual endpoint much slower than another.
The calculation does not manufacture progress from elapsed time.

## Verification

Tests cover the default worker count, fractional original/expanded collector
shares, a large endpoint list, retries counted once, live updates before the
pool exits, managed-mode suppression, monotonic values, private atomic writes,
no double counting when a collector completes, and reserving final completion
for report export. Existing concurrency, merge, timeout, cancellation, and
local HTTP integration tests remain applicable.

These changes apply to the original source project. The managed installed
runtime must be rebuilt to include them; already-running scans retain their
previously loaded copy.
<!-- Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com -->
