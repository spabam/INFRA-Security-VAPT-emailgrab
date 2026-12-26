#!/bin/bash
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

# EmailGrab
# =========
#
# Copyright (c) 2026-2036 Andrea Bodei <info at andreabodei.com>
# Version: 2.0.1.202510210253
#
# This script runs the email finding tools sequentially and merges their
# outputs into a single, ordered, unique list of email addresses.
#
# WHAT THIS SCRIPT DOES:
# =====================
# 1. Resolves the original domain's mail server (MX) via dig/host/nslookup and nmap-scans
#    its typical email ports: smtp(25), smtps(465), pop3(110), pop3s(995),
#    imap(143), imaps(993), plus http(80) and https(443)
# 2. Discovers HTTP(S) services on every open TCP port, then runs the Web
#    Email Checker (email_checker.py) against every confirmed endpoint
# 3. Runs the Whois Email Checker (whois_email_checker.py) to extract from whois
# 4. Runs the Search Engine Email Checker (search_email_checker.py) to search Google, DuckDuckGo, Yahoo
# 5. Runs the GPG/PGP Email Checker (gpg_email_checker.py) to search GPG key servers
# 6. Runs the Web Email Finder (web_email_finder.py) to scrape common pages
# 7. Runs the GitHub Email Checker (github_email_checker.py) to search public GitHub code
# 8. Runs the EmailHarvester Email Checker (emailharvester_checker.py) to use EmailHarvester
# 9. Runs the TheHarvester Email Checker (theharvester_checker.py) to use TheHarvester
# 10. Optionally discovers subdomains via the private managed subdomain worker
#     and scans them with web/whois/webfinder, or all enabled tools with --full
# 11. Merges all found emails into a single, deduplicated, sorted list with source attribution
# 12. Provides comprehensive reporting and statistics
# 13. Exports results in multiple formats (text, CSV, JSON)
#
# USAGE:
# ======
# ./run_enumeration.sh <target> [target ...] [options]
#
# EXAMPLES:
# =========
# ./run_enumeration.sh https://example.com
# ./run_enumeration.sh example.com
# ./run_enumeration.sh andreabodei.com haxor.ai infrascan.net
# ./run_enumeration.sh https://example.com --output all_emails.txt
# ./run_enumeration.sh example.com --output results.csv --format csv
# ./run_enumeration.sh --help
#
# REQUIREMENTS:
# ============
# - All email finder tools must be set up using their respective setup scripts
# - The EmailGrab component Python environment must be configured
# - whois command-line tool must be installed
# - Internet connection for search engine queries
#
# LICENSE:
# ========
# This script is provided as-is for educational and security assessment purposes.
# Use responsibly and in accordance with applicable laws and regulations.

# Fail on unset variables and surface failures inside pipelines. `set -e` is
# deliberately NOT enabled: control flow throughout relies on explicit
# exit-code checks and `|| return 1`, which -e would short-circuit.
set -uo pipefail

if [[ "${EMAILGRAB_SOURCE_ONLY:-false}" != true ]]; then
    EMAILGRAB_RUNTIME_ENTRY="$(/usr/bin/getent passwd aiuser 2>/dev/null || true)"
    EMAILGRAB_RUNTIME_UID="$(printf '%s\n' "$EMAILGRAB_RUNTIME_ENTRY" | /usr/bin/awk -F: 'NR == 1 {print $3}')"
    EMAILGRAB_RUNTIME_HOME="$(printf '%s\n' "$EMAILGRAB_RUNTIME_ENTRY" | /usr/bin/awk -F: 'NR == 1 {print $6}')"
    [[ -n "${EMAILGRAB_RUNTIME_HOME}" ]] || { printf 'emailgrab: invalid aiuser account\n' >&2; exit 77; }
    export HOME="${EMAILGRAB_RUNTIME_HOME}" USER=aiuser LOGNAME=aiuser
    export EMAILGRAB_VENV_DIR="${EMAILGRAB_RUNTIME_HOME}/.local/share/vantage/emailgrab/venv"
    export PATH="${EMAILGRAB_VENV_DIR}/bin:${VANTAGE_RUNTIME_PATH:-/opt/infrascan/priv:${HOME}/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin}"
    export PYTHONNOUSERSITE=1
    export VIRTUAL_ENV="$EMAILGRAB_VENV_DIR"
    unset PYTHONHOME PYTHONPATH
else
    EMAILGRAB_RUNTIME_ENTRY="$(/usr/bin/getent passwd aiuser 2>/dev/null || true)"
    EMAILGRAB_RUNTIME_HOME="$(printf '%s\n' "$EMAILGRAB_RUNTIME_ENTRY" | /usr/bin/awk -F: 'NR == 1 {print $6}')"
    [[ -n "$EMAILGRAB_RUNTIME_HOME" ]] || return 77 2>/dev/null || exit 77
    export EMAILGRAB_VENV_DIR="${EMAILGRAB_RUNTIME_HOME}/.local/share/vantage/emailgrab/venv"
fi

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
# shellcheck disable=SC2034  # CYAN kept alongside the other palette colors for future use
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Script directory
EMAILGRAB_PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT_DIR="$EMAILGRAB_PROJECT_DIR/scripts"
INVOCATION_DIR="${VANTAGE_RESULTS_DIR:-${EMAILGRAB_INVOCATION_DIR:-$(pwd -P)}}"
if [[ "${EMAILGRAB_SOURCE_ONLY:-false}" != true ]]; then
    mkdir -p -- "${INVOCATION_DIR}"
fi
VANTAGE_ROOT_DIR="${VANTAGE_ROOT_DIR:-$(cd "$EMAILGRAB_PROJECT_DIR/../../.." 2>/dev/null && pwd)}"
EMAILGRAB_NMAP_POLICY_AVAILABLE=0
EMAILGRAB_NMAP_POLICY_HELPER="$VANTAGE_ROOT_DIR/orchestra/suite-installer/lib/nmap.sh"
if [ -f "$EMAILGRAB_NMAP_POLICY_HELPER" ] &&
   [ ! -L "$EMAILGRAB_NMAP_POLICY_HELPER" ] &&
   [ -r "$EMAILGRAB_NMAP_POLICY_HELPER" ]; then
    # shellcheck source=/dev/null
    source "$EMAILGRAB_NMAP_POLICY_HELPER"
    EMAILGRAB_NMAP_POLICY_AVAILABLE=1
fi

# A managed EmailGrab scan is already inside the authenticated aiuser
# boundary. Keep nested discovery in this run's spool by invoking the exact
# private workers; re-entering a public alias would allocate a sibling spool
# and make the portscan report/output paths fail containment checks. Explicit
# overrides remain available only to source-only tests, a marker the installed
# dispatcher never forwards.
if [[ "${EMAILGRAB_SOURCE_ONLY:-false}" == true ]]; then
    PORTSCAN_BIN="${EMAILGRAB_PORTSCAN_BIN-/usr/bin/portscan}"
    DOMAINSCAN_BIN="${EMAILGRAB_DOMAINSCAN_BIN-/usr/bin/domainscan}"
    SUBDOMAIN_BIN="${EMAILGRAB_SUBDOMAIN_BIN-/usr/bin/subdomain}"
else
    PORTSCAN_BIN=/opt/infrascan/bin/portscan
    DOMAINSCAN_BIN=/opt/infrascan/bin/subdomain
    SUBDOMAIN_BIN=/opt/infrascan/bin/subdomain
fi
WEB_SERVICE_PROBE_TIMEOUT="${EMAILGRAB_WEB_PROBE_TIMEOUT:-3.0}"
WEB_SERVICE_PROBE_WORKERS="${EMAILGRAB_WEB_PROBE_WORKERS:-16}"
WEB_ENDPOINT_WORKERS="${EMAILGRAB_ENDPOINT_WORKERS:-10}"
WEB_ENDPOINT_PID=""

# Wall-clock bound for every external tool invocation, in seconds. A tarpit
# that completes the TCP handshake and then never sends a byte would otherwise
# stall a collector forever, and the retry loops double the stall. 600s is
# generous for the slowest collector (theharvester -b all) while still bounding
# the run; set to 0 to disable the bound entirely. TOOL_KILL_GRACE is how long
# a tool gets to exit on SIGTERM before it is SIGKILLed.
TOOL_TIMEOUT="${EMAILGRAB_TOOL_TIMEOUT:-600}"
TOOL_KILL_GRACE="${EMAILGRAB_TOOL_KILL_GRACE:-15}"
# timeout(1) reports 124 when it kills on the limit and 137 for the -k SIGKILL.
TOOL_TIMEOUT_EXIT=124
TOOL_KILL_EXIT=137
TIMEOUT_BIN="$(command -v timeout 2>/dev/null || true)"

# Default values
OUTPUT_FILE=""
OUTPUT_FORMAT="txt"
TARGETS=()
TARGETS_DISPLAY=""
TARGET_COUNT=0
ORIGINAL_TARGETS=()
ORIGINAL_TARGETS_DISPLAY=""
ORIGINAL_TARGET_COUNT=0
VERBOSE=false
DEBUG=false
SILENT=true
MAX_DEPTH=3
MAX_PAGES=20
THREADS=3
DELAY=1.0
SEARCH_ENGINES="google,duckduckgo,yahoo"
DEFAULT_TOOLS="subdomains,mail,web,whois,search,gpg,webfinder,github,extra,emailharvester,theharvester"
SUBDOMAIN_EMAIL_TOOLS="web,whois,webfinder"
# Web-crawl port discovery only needs the ports that actually serve HTTP(S).
# A full 1-65535 TCP connect scan per host could run up to the whole tool
# timeout each time, and it was repeated for the original target and for every
# discovered subdomain in turn, so the osint/emailgrab phase could take hours
# (and routinely hit the per-tool timeout). Scan the curated common-port set
# instead -- it covers 80/443/8080/8443/8888/9090 -- and let the HTTP(S) probe
# that follows confirm which open ports are web. Override with any tcp_scanner
# selector, e.g. EMAILGRAB_WEB_PORT_SCAN="--range 1-1024".
read -r -a WEB_PORT_SCAN_ARGS <<< "${EMAILGRAB_WEB_PORT_SCAN:---common}"
# The Nmap fallback (used only when the managed portscan worker is unavailable
# or produced no report) must stay bounded for the same reason: '-p-' scanned
# all 65535 ports per host. Scan a curated web-facing port list instead.
WEB_PORT_NMAP_SPEC="${EMAILGRAB_WEB_PORT_NMAP_SPEC:-80,81,443,2082,2083,2086,2087,2095,2096,3000,4443,5000,7001,7002,8000,8008,8080,8081,8088,8090,8181,8443,8888,9000,9080,9090,9200,9443}"
# Upper bound on how many discovered subdomains are rescanned with the full
# enabled tool set. Subdomain discovery can return hundreds of hosts (and
# cybersquat-style permutations), and rescanning each one serially is what let
# the phase run unbounded. 0 disables the cap. The original target is always
# scanned and never counts against this limit.
MAX_SUBDOMAIN_TARGETS="${EMAILGRAB_MAX_SUBDOMAIN_TARGETS:-50}"
REQUESTED_TOOLS="$DEFAULT_TOOLS"
SKIPPED_TOOLS=""
SEARCH_INSECURE=false
TOR_ENABLED=false
FULL_MODE=false
RUN_SUBDOMAINS=false
RUN_MAIL=false
RUN_WEB=false
RUN_WHOIS=false
RUN_SEARCH=false
RUN_GPG=false
RUN_WEBFINDER=false
RUN_GITHUB=false
RUN_EXTRA=false
RUN_EMAILHARVESTER=false
RUN_THEHARVESTER=false
EMAIL_TOOL_STEPS=9

# Mail server recon: typical email ports plus web ports
# smtp(25), smtps(465), pop3(110), pop3s(995), imap(143), imaps(993), http(80), https(443)
MAIL_PORTS="25,465,110,995,143,993,80,443"
MAIL_PORTS_HUMAN="smtp(25), smtps(465), pop3(110), pop3s(995), imap(143), imaps(993), http(80), https(443)"
RESOLVER=""
MAILSERVER_HOSTS=()

# Temporary files. TEMP_DIR is a predictable placeholder at parse time (so the
# derived paths exist for source-only/test use); main() replaces it with a
# securely-created mktemp directory before any file is written.
TEMP_DIR="/tmp/email_finders_$$"

# Derive every temp path from the current $TEMP_DIR. Re-invoked by main() after
# TEMP_DIR is swapped for a secure mktemp -d directory.
configure_temp_paths() {
    WEB_EMAILS_FILE="$TEMP_DIR/web_emails.txt"
    WHOIS_EMAILS_FILE="$TEMP_DIR/whois_emails.txt"
    SEARCH_EMAILS_FILE="$TEMP_DIR/search_emails.txt"
    WEBFINDER_EMAILS_FILE="$TEMP_DIR/webfinder_emails.txt"
    GITHUB_EMAILS_FILE="$TEMP_DIR/github_emails.txt"
    EXTRA_EMAILS_FILE="$TEMP_DIR/extra_emails.txt"
    MERGED_EMAILS_FILE="$TEMP_DIR/merged_emails.txt"
    EMAIL_SOURCE_MAP_FILE="$TEMP_DIR/email_sources.json"
    MERGE_SUMMARY_FILE="$TEMP_DIR/merge_summary.env"
    MAILSERVER_RECON_FILE="$TEMP_DIR/mailserver_recon.txt"
    ALL_MAILSERVER_RECON_FILE="$TEMP_DIR/all_mailserver_recon.txt"
    TARGET_SUMMARY_FILE="$TEMP_DIR/target_summaries.tsv"
    TARGET_WORK_DIR="$TEMP_DIR"
    EMAIL_SCAN_TARGETS_FILE="$TEMP_DIR/email_scan_targets.txt"
    DISCOVERED_SUBDOMAINS_FILE="$TEMP_DIR/discovered_subdomains.txt"
    SUBDOMAIN_SUMMARY_FILE="$TEMP_DIR/subdomain_summaries.tsv"
    AUTOMATIC_EMAIL_LIST_DIR="$TEMP_DIR/automatic_email_lists"
}
configure_temp_paths
TARGET_MERGED_EMAILS_FILE=""
TARGET_EMAIL_SOURCE_MAP_FILE=""
TARGET_MERGE_SUMMARY_FILE=""
FINAL_SOURCE_ARGS=()
SUBDOMAIN_TOOL_CMD=""
SUBDOMAIN_TOOL_NAME=""
AUTOMATIC_EMAIL_LIST_FILES=()

# Statistics
WEB_EMAILS_COUNT=0
WHOIS_EMAILS_COUNT=0
SEARCH_EMAILS_COUNT=0
GPG_EMAILS_COUNT=0
WEBFINDER_EMAILS_COUNT=0
GITHUB_EMAILS_COUNT=0
EXTRA_EMAILS_COUNT=0
EMAILHARVESTER_EMAILS_COUNT=0
THEHARVESTER_EMAILS_COUNT=0
TOTAL_EMAILS_COUNT=0
UNIQUE_EMAILS_COUNT=0
MAILSERVER_COUNT=0
SUBDOMAIN_COUNT=0
AGG_WEB_EMAILS_COUNT=0
AGG_WHOIS_EMAILS_COUNT=0
AGG_SEARCH_EMAILS_COUNT=0
AGG_GPG_EMAILS_COUNT=0
AGG_WEBFINDER_EMAILS_COUNT=0
AGG_GITHUB_EMAILS_COUNT=0
AGG_EXTRA_EMAILS_COUNT=0
AGG_EMAILHARVESTER_EMAILS_COUNT=0
AGG_THEHARVESTER_EMAILS_COUNT=0
AGG_MAILSERVER_COUNT=0
ALL_MAILSERVER_HOSTS=()
START_TIME=$(date +%s)

# Progress tracking. Compact mode renders the bar; every mode publishes the
# machine-readable file. The plan is recomputed after --tools/--skip-tools.
TOTAL_STEPS=9
CURRENT_STEP=0
LAST_PROGRESS_PERCENT=0
INITIAL_PROGRESS_PERCENT=0
PROGRESS_WIDTH=32
EMAILGRAB_RUNTIME_TIMESTAMP="$(date -u +%Y%m%dT%H%M%S%NZ)"
EMAILGRAB_RUNTIME_STEM=".emailgrab.${VANTAGE_RUNTIME_UID:-${EUID}}.${EMAILGRAB_RUNTIME_TIMESTAMP}"
EMAILGRAB_PROGRESS_FILE="${EMAILGRAB_PROGRESS_FILE:-${INFRA_PROGRESS_FILE:-${INVOCATION_DIR}/${EMAILGRAB_RUNTIME_STEM}.progress}}"
EMAILGRAB_LOG_FILE="${EMAILGRAB_LOG_FILE:-${INFRA_LOG_FILE:-${INVOCATION_DIR}/${EMAILGRAB_RUNTIME_STEM}.log}}"
EMAILGRAB_LOG_INITIALIZED=false
PROGRESS_ORIGINAL_TOTAL=0
PROGRESS_ORIGINAL_DONE=0
PROGRESS_DISCOVERY_TOTAL=0
PROGRESS_DISCOVERY_DONE=0
PROGRESS_EXPANDED_TOTAL=0
PROGRESS_EXPANDED_DONE=0
PROGRESS_EXPANDED_KNOWN=false
PROGRESS_FINALIZED=false

# Function to print colored output
print_status() {
    if [ "$SILENT" = true ]; then
        return
    fi
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    if [ "$SILENT" = true ]; then
        return
    fi
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    if [ "$SILENT" = true ]; then
        return
    fi
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
    if [ "$SILENT" = true ]; then
        return
    fi
    echo -e "${PURPLE}$1${NC}"
}

print_result_header() {
    echo -e "${PURPLE}$1${NC}"
}

maybe_blank_line() {
    if [ "$SILENT" != true ]; then
        echo ""
    fi
}

write_progress_value() {
    local value="$1"
    local destination="$EMAILGRAB_PROGRESS_FILE"
    local directory temporary

    [ -n "$destination" ] || return 0
    directory="$(dirname -- "$destination")"
    [ -d "$directory" ] || return 0
    temporary="$(mktemp "${directory}/.emailgrab-progress.XXXXXX")" || return 0
    if printf '%s' "$value" > "$temporary" \
        && chmod 0600 "$temporary" \
        && mv -f -- "$temporary" "$destination"; then
        return 0
    fi
    [ ! -e "$temporary" ] || rm -f -- "$temporary" 2>/dev/null || true
    return 0
}

initialize_runtime_log() {
    local directory temporary

    [ "$EMAILGRAB_LOG_INITIALIZED" = false ] || return 0
    [ -n "$EMAILGRAB_PROGRESS_FILE" ] && [ -n "$EMAILGRAB_LOG_FILE" ] || {
        print_error "Progress and log paths must not be empty"
        return 2
    }
    [ "$EMAILGRAB_PROGRESS_FILE" != "$EMAILGRAB_LOG_FILE" ] || {
        print_error "Progress and log paths must be different"
        return 2
    }
    if [ -L "$EMAILGRAB_PROGRESS_FILE" ] || [ -L "$EMAILGRAB_LOG_FILE" ]; then
        print_error "Progress and log paths must not be symbolic links"
        return 2
    fi
    directory="$(dirname -- "$EMAILGRAB_LOG_FILE")"
    mkdir -p -- "$directory" || return 1
    directory="$(dirname -- "$EMAILGRAB_PROGRESS_FILE")"
    mkdir -p -- "$directory" || return 1
    temporary="$(mktemp "$(dirname -- "$EMAILGRAB_LOG_FILE")/.emailgrab-log.XXXXXX")" \
        || return 1
    if ! : > "$temporary" || ! chmod 0600 "$temporary" \
        || ! mv -f -- "$temporary" "$EMAILGRAB_LOG_FILE"; then
        [ ! -e "$temporary" ] || rm -f -- "$temporary" 2>/dev/null || true
        return 1
    fi
    EMAILGRAB_LOG_INITIALIZED=true
    if command -v tee >/dev/null 2>&1; then
        exec > >(tee -a -- "$EMAILGRAB_LOG_FILE") \
            2> >(tee -a -- "$EMAILGRAB_LOG_FILE" >&2)
    fi
}

progress_render_enabled() {
    [ "${VAPTSCAN_MANAGED_PROGRESS:-0}" != 1 ]
}

# Fixed-point hundredths of a percentage point avoid shell float arithmetic.
progress_to_units() {
    local value="$1" whole fraction
    whole="${value%%.*}"
    fraction=00
    if [[ "$value" == *.* ]]; then
        fraction="${value#*.}00"
        fraction="${fraction:0:2}"
    fi
    printf '%s' "$((10#$whole * 100 + 10#$fraction))"
}

progress_from_units() {
    local units="$1"
    if [ "$((units % 100))" -eq 0 ]; then
        printf '%s' "$((units / 100))"
    else
        printf '%d.%02d' "$((units / 100))" "$((units % 100))"
    fi
}

progress_emit() {
    local percent="$1"
    local detail="${2:-}"
    local units previous

    units="$(progress_to_units "$percent")"
    previous="$(progress_to_units "$LAST_PROGRESS_PERCENT")"
    if [ "$units" -lt "$previous" ]; then
        units="$previous"
    fi
    if [ "$units" -gt 10000 ]; then
        units=10000
    fi
    percent="$(progress_from_units "$units")"
    LAST_PROGRESS_PERCENT="$percent"
    write_progress_value "$percent"
    if progress_render_enabled; then
        render_progress_line "$percent" "$detail"
        if [ "$units" -ge 10000 ]; then
            echo ""
        fi
    fi
}

progress_calculate_units() {
    local partial_phase="${1:-}" partial="${2:-0}"
    local original=0 expanded=0 units=0 initial

    # partial is the processed fraction of the current collector in 1/10000
    # units, not another completed collector or another top-level activity.
    [ "$partial_phase" = original ] && original="$partial"
    [ "$partial_phase" = expanded ] && expanded="$partial"

    if [ "$RUN_SUBDOMAINS" = true ]; then
        # Dynamic subdomain fan-out cannot safely change a simple denominator
        # after work has started. Reserve fixed ranges for each phase instead:
        # original collectors 0-45, discovery 45-55, expanded collectors
        # 55-95, and merge/export 95-100.
        if [ "$PROGRESS_ORIGINAL_TOTAL" -gt 0 ]; then
            units=$(((PROGRESS_ORIGINAL_DONE * 10000 + original) * 4500 / (PROGRESS_ORIGINAL_TOTAL * 10000)))
        else
            units=4500
        fi
        if [ "$PROGRESS_DISCOVERY_TOTAL" -gt 0 ]; then
            units=$((units + PROGRESS_DISCOVERY_DONE * 1000 / PROGRESS_DISCOVERY_TOTAL))
        else
            units=$((units + 1000))
        fi
        if [ "$PROGRESS_EXPANDED_KNOWN" = true ]; then
            if [ "$PROGRESS_EXPANDED_TOTAL" -gt 0 ]; then
                units=$((units + (PROGRESS_EXPANDED_DONE * 10000 + expanded) * 4000 / (PROGRESS_EXPANDED_TOTAL * 10000)))
            else
                units=$((units + 4000))
            fi
        fi
    elif [ "$PROGRESS_ORIGINAL_TOTAL" -gt 0 ]; then
        units=$(((PROGRESS_ORIGINAL_DONE * 10000 + original) * 9500 / (PROGRESS_ORIGINAL_TOTAL * 10000)))
    else
        units=9500
    fi

    if [ "$PROGRESS_FINALIZED" = true ]; then
        units=10000
    elif [ "$units" -gt 9500 ]; then
        units=9500
    fi
    initial="$(progress_to_units "$INITIAL_PROGRESS_PERCENT")"
    if [ "$units" -lt "$initial" ]; then
        units="$initial"
    fi
    printf '%s' "$units"
}

progress_calculate() {
    progress_from_units "$(progress_calculate_units "${1:-}" "${2:-0}")"
}

progress_init() {
    PROGRESS_ORIGINAL_TOTAL=$((EMAIL_TOOL_STEPS * ORIGINAL_TARGET_COUNT))
    PROGRESS_ORIGINAL_DONE=0
    if [ "$RUN_SUBDOMAINS" = true ]; then
        PROGRESS_DISCOVERY_TOTAL="$ORIGINAL_TARGET_COUNT"
    else
        PROGRESS_DISCOVERY_TOTAL=0
    fi
    PROGRESS_DISCOVERY_DONE=0
    PROGRESS_EXPANDED_TOTAL=0
    PROGRESS_EXPANDED_DONE=0
    PROGRESS_EXPANDED_KNOWN=false
    PROGRESS_FINALIZED=false
    LAST_PROGRESS_PERCENT=0
    progress_emit "$INITIAL_PROGRESS_PERCENT" ""
}

render_progress_line() {
    local percent="$1"
    local units
    units="$(progress_to_units "$percent")"
    local filled=$((units * PROGRESS_WIDTH / 10000))
    local empty=$((PROGRESS_WIDTH - filled))
    local bar_filled
    local bar_empty

    bar_filled="$(printf '%*s' "$filled" "" | tr ' ' '#')"
    bar_empty="$(printf '%*s' "$empty" "" | tr ' ' '-')"
    [[ "$percent" == *.* ]] || percent="${percent}.0"
    if [ -t 1 ]; then
        printf "\rProgress: [%s%s] %5s%%" \
            "$bar_filled" "$bar_empty" "$percent"
    else
        printf "Progress: [%s%s] %5s%%\n" \
            "$bar_filled" "$bar_empty" "$percent"
    fi
}

progress_heartbeat() {
    local detail="$1"
    if progress_render_enabled; then
        render_progress_line "$LAST_PROGRESS_PERCENT" "$detail"
    fi
}

progress_update() {
    local phase="${1:-original}"
    local percent

    CURRENT_STEP=$((CURRENT_STEP + 1))
    case "$phase" in
        original)
            if [ "$PROGRESS_ORIGINAL_DONE" -lt "$PROGRESS_ORIGINAL_TOTAL" ]; then
                PROGRESS_ORIGINAL_DONE=$((PROGRESS_ORIGINAL_DONE + 1))
            fi
            ;;
        discovery)
            if [ "$PROGRESS_DISCOVERY_DONE" -lt "$PROGRESS_DISCOVERY_TOTAL" ]; then
                PROGRESS_DISCOVERY_DONE=$((PROGRESS_DISCOVERY_DONE + 1))
            fi
            ;;
        expanded)
            if [ "$PROGRESS_EXPANDED_DONE" -lt "$PROGRESS_EXPANDED_TOTAL" ]; then
                PROGRESS_EXPANDED_DONE=$((PROGRESS_EXPANDED_DONE + 1))
            fi
            ;;
    esac
    percent="$(progress_calculate)"
    progress_emit "$percent" ""
}

progress_set_expanded_total() {
    PROGRESS_EXPANDED_TOTAL="$1"
    PROGRESS_EXPANDED_DONE=0
    PROGRESS_EXPANDED_KNOWN=true
    progress_emit "$(progress_calculate)" ""
}

progress_complete() {
    PROGRESS_FINALIZED=true
    progress_emit 100 ""
}

# Function to show usage
show_usage() {
    echo "EmailGrab"
    echo "================================"
    echo ""
    echo "Copyright (c) 2026-2036 Andrea Bodei - info at andreabodei.com"
    echo ""
    echo "This script runs the email finding tools and merges their outputs."
    echo ""
    echo "USAGE:"
    echo "  $0 [options] <target> [target ...] [options]"
    echo "  Options, including --full, may appear before or after targets."
    echo ""
    echo "ARGUMENTS:"
    echo "  target                 One or more URLs/domains to analyze"
    echo ""
    echo "OPTIONS:"
    echo "  --output, -o FILE      Additional TXT/CSV/JSON report path"
    echo "  --progress-file FILE   Override the hidden numeric progress file"
    echo "  --log-file FILE        Override the hidden runtime log file"
    echo "  --format FORMAT        Output format: txt, csv, json (default: txt)"
    echo "  --max-depth N          Maximum crawling depth for web checker (default: 3)"
    echo "  --max-pages N          Maximum pages to crawl (default: 20)"
    echo "  --threads N            Crawler threads per endpoint (default: 3)"
    echo "  --endpoint-workers N   Concurrent endpoint crawlers (default: 10)"
    echo "                         EMAILGRAB_ENDPOINT_WORKERS; use 1 for serial crawling."
    echo "  --delay N              Delay between requests in seconds (default: 1.0)"
    echo "  --tool-timeout N       Wall-clock limit per external tool run, in seconds"
    echo "                         (default: 600, 0 disables; EMAILGRAB_TOOL_TIMEOUT)."
    echo "                         A tool that hits the limit is killed and reported as"
    echo "                         a failure, never as a run that found no emails."
    echo "  --engines ENGINES      Comma-separated search engines (default: google,duckduckgo,yahoo)"
    echo "  --tools TOOLS          Replace the default tool set for original targets"
    echo "                         (default: $DEFAULT_TOOLS)"
    echo "  --skip-tools TOOLS     Comma-separated tools to skip from --tools/default"
    echo "  --full                 Reuse/run domainscan and run the full selected email"
    echo "                         tool set on every discovered subdomain (capped by"
    echo "                         EMAILGRAB_MAX_SUBDOMAIN_TARGETS, default 50, 0=unlimited)."
    echo "  --insecure             Disable TLS certificate verification for search engine requests"
    echo "  --tor                  Route scanner connections through Tor using torproxy (127.0.0.1:9050)"
    echo "  --verbose, -v          Enable verbose output (disables silent mode)"
    echo "  --debug                Enable debug output (disables silent mode)"
    echo "  --silent               Use compact default output: copyright, progress, results"
    echo "  --banner               Show banner and exit"
    echo "  --help, -h             Show this help message"
    echo ""
    echo "EXAMPLES:"
    echo "  $0 https://example.com"
    echo "  $0 example.com"
    echo "  $0 andreabodei.com haxor.ai infrascan.net"
    echo "  $0 https://example.com --output all_emails.txt"
    echo "  $0 example.com --output results.csv --format csv"
    echo "  $0 https://example.com --max-depth 2 --max-pages 10"
    echo "  $0 example.com --tools subdomains,web,whois,webfinder"
    echo "  $0 --full example.com"
    echo "  $0 example.com --full"
    echo "  $0 example.com --skip-tools subdomains"
    echo "  $0 example.com --tools github"
    echo "  $0 example.com --skip-tools emailharvester,theharvester"
    echo ""
    echo "AVAILABLE TOOLS:"
    echo "  subdomains       Subdomain Discovery - Expands targets using domainscan/subdomain"
    echo "  mail             Mail Server Recon - Resolves MX and scans email/web ports"
    echo "  web              Web Email Checker - Discovers all HTTP(S) ports and crawls them"
    echo "  whois            Whois Email Checker - Extracts emails from whois data"
    echo "  search           Search Engine Email Checker - Searches Google, DuckDuckGo, Yahoo"
    echo "  gpg              GPG/PGP Email Checker - Searches GPG key servers"
    echo "  webfinder        Web Email Finder - Scrapes common pages and email patterns"
    echo "  github           GitHub Email Checker - Searches public GitHub code and commits"
    echo "  extra            Passive Sources - crt.sh, security.txt, DNS SOA, RDAP (+Hunter.io if HUNTER_API_KEY)"
    echo "  emailharvester   EmailHarvester Email Checker"
    echo "  theharvester     TheHarvester Email Checker"
    echo ""
    echo "SUBDOMAIN / DOMAINSCAN INTEGRATION:"
    echo "  The subdomains module is enabled by default. A managed scan invokes the"
    echo "  exact private /opt/infrascan/bin/subdomain worker in the same run spool."
    echo "  Outside --full, it runs that worker as:"
    echo "    <scanner> <domain> --output <temporary-file>"
    echo "  Valid discovered hosts are rescanned with the enabled tools among:"
    echo "    $SUBDOMAIN_EMAIL_TOOLS"
    echo "  --tools replaces the defaults, so include subdomains (or its domainscan"
    echo "  or subdomain alias) plus at least one of those email collectors:"
    echo "    $0 example.com --tools subdomains,web,whois,webfinder"
    echo "  If the private worker is unavailable, EmailGrab skips expansion and keeps"
    echo "  the original-target results. Outside --full, disable expansion with"
    echo "  --skip-tools subdomains; --full always retains one domainscan pass."
    echo "  With --full, EmailGrab first reuses a valid same-target domainscan TXT/JSON"
    echo "  report from the launch directory, or creates persistent <target>.domains.txt"
    echo "  and <target>.domains.json reports with the private subdomain worker. Original targets"
    echo "  are scanned first; every discovered subdomain then runs the complete enabled"
    echo "  email tool set (respecting explicit --tools and --skip-tools selections)."
    echo ""
    echo "WEB CRAWL / PORT-SCAN INTEGRATION:"
    echo "  The web module always keeps HTTPS/443 and HTTP/80 as crawl seeds. Before"
    echo "  directory crawling, it looks in the launch directory for a valid same-target"
    echo "  portscan JSON or HTML report (JSON is preferred when both exist)."
    echo "  A valid matching report skips a new scan even when it contains no open ports."
    echo "  Without a matching report, EmailGrab scans the common web-facing TCP ports"
    echo "  through the private /opt/infrascan/bin/portscan worker (EMAILGRAB_WEB_PORT_SCAN,"
    echo "  default --common), then falls back to the validated managed Nmap executable on"
    echo "  the same bounded port list (EMAILGRAB_WEB_PORT_NMAP_SPEC). A full 1-65535 scan"
    echo "  per host, repeated for every discovered subdomain, made this phase run for"
    echo "  hours; set EMAILGRAB_WEB_PORT_SCAN=\"--range 1-65535\" to restore it. Every open"
    echo "  TCP port found is actively probed with both HTTP and HTTPS regardless of its"
    echo "  service label; every responding endpoint, including nonstandard ports, is"
    echo "  crawled for webpage email addresses."
    echo ""
    echo "DEFAULT TOOLS:"
    echo "  1. Subdomain Discovery - Uses /opt/infrascan/bin/subdomain,"
    echo "     then scans discovered subdomains with: $SUBDOMAIN_EMAIL_TOOLS"
    echo "  2. Mail Server Recon - Resolves MX (mail server) via dig/host/nslookup,"
    echo "     then nmap-scans email ports: smtp(25), smtps(465), pop3(110),"
    echo "     pop3s(995), imap(143), imaps(993), http(80), https(443)"
    echo "  3. Web Email Checker - Discovers HTTP(S) on every open TCP port and crawls each endpoint"
    echo "  4. Whois Email Checker - Extracts emails from whois data"
    echo "  5. Search Engine Email Checker - Searches Google, DuckDuckGo, Yahoo"
    echo "  6. GPG/PGP Email Checker - Searches GPG key servers"
    echo "  7. Web Email Finder - Scrapes common pages and email patterns"
    echo "  8. GitHub Email Checker - Searches public GitHub code and commit metadata"
    echo "  9. Passive Extra Sources - crt.sh, security.txt, DNS SOA, RDAP (+Hunter.io if keyed)"
    echo " 10. EmailHarvester Email Checker - Uses EmailHarvester"
    echo " 11. TheHarvester Email Checker - Uses TheHarvester"
    echo ""
    echo "OUTPUT:"
    echo "  For each original target, always writes BOTH:"
    echo "    <normalized-target>.emails.txt  - sorted, deduplicated addresses, one per line"
    echo "    <normalized-target>.emails.json - the same list plus per-email source attribution"
    echo "  An empty result still creates both files (empty list). --output creates an"
    echo "  additional consolidated report and cannot use either reserved automatic name."
    echo ""
}

normalize_tool_name() {
    local tool
    tool="$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]' | tr -d '[:space:]')"

    case "$tool" in
        subdomains|subdomain|domainscan|domain-scan|subdomain-discovery)
            echo "subdomains"
            ;;
        mail|mailserver|mailserver-recon|recon)
            echo "mail"
            ;;
        web|crawler|emailchecker|email-checker)
            echo "web"
            ;;
        whois)
            echo "whois"
            ;;
        search|searchengine|search-engine)
            echo "search"
            ;;
        gpg|pgp)
            echo "gpg"
            ;;
        webfinder|web-finder|web_email_finder)
            echo "webfinder"
            ;;
        github|gh|github-code|github_code)
            echo "github"
            ;;
        extra|extrasources|extra-sources|passive|crtsh|rdap)
            echo "extra"
            ;;
        emailharvester|email-harvester)
            echo "emailharvester"
            ;;
        theharvester|the-harvester)
            echo "theharvester"
            ;;
        *)
            return 1
            ;;
    esac
}

set_tool_enabled() {
    local tool="$1"
    local enabled="$2"

    case "$tool" in
        subdomains) RUN_SUBDOMAINS="$enabled" ;;
        mail) RUN_MAIL="$enabled" ;;
        web) RUN_WEB="$enabled" ;;
        whois) RUN_WHOIS="$enabled" ;;
        search) RUN_SEARCH="$enabled" ;;
        gpg) RUN_GPG="$enabled" ;;
        webfinder) RUN_WEBFINDER="$enabled" ;;
        github) RUN_GITHUB="$enabled" ;;
        extra) RUN_EXTRA="$enabled" ;;
        emailharvester) RUN_EMAILHARVESTER="$enabled" ;;
        theharvester) RUN_THEHARVESTER="$enabled" ;;
    esac
}

apply_tool_list() {
    local list="$1"
    local enabled="$2"
    local item
    local tool

    IFS=',' read -ra requested_items <<< "$list"
    for item in "${requested_items[@]}"; do
        [ -z "$(printf '%s' "$item" | tr -d '[:space:]')" ] && continue
        if ! tool="$(normalize_tool_name "$item")"; then
            print_error "Unknown tool: $item"
            echo "Valid tools: subdomains, mail, web, whois, search, gpg, webfinder, github, extra, emailharvester, theharvester"
            exit 1
        fi
        set_tool_enabled "$tool" "$enabled"
    done
}

configure_tool_selection() {
    local count=0
    local email_count=0

    RUN_SUBDOMAINS=false
    RUN_MAIL=false
    RUN_WEB=false
    RUN_WHOIS=false
    RUN_SEARCH=false
    RUN_GPG=false
    RUN_WEBFINDER=false
    RUN_GITHUB=false
    RUN_EXTRA=false
    RUN_EMAILHARVESTER=false
    RUN_THEHARVESTER=false

    apply_tool_list "$REQUESTED_TOOLS" true
    if [ -n "$SKIPPED_TOOLS" ]; then
        apply_tool_list "$SKIPPED_TOOLS" false
    fi

    for enabled in "$RUN_SUBDOMAINS" "$RUN_MAIL" "$RUN_WEB" "$RUN_WHOIS" "$RUN_SEARCH" "$RUN_GPG" \
        "$RUN_WEBFINDER" "$RUN_GITHUB" "$RUN_EXTRA" "$RUN_EMAILHARVESTER" "$RUN_THEHARVESTER"; do
        if [ "$enabled" = true ]; then
            count=$((count + 1))
        fi
    done

    for enabled in "$RUN_MAIL" "$RUN_WEB" "$RUN_WHOIS" "$RUN_SEARCH" "$RUN_GPG" \
        "$RUN_WEBFINDER" "$RUN_GITHUB" "$RUN_EXTRA" "$RUN_EMAILHARVESTER" "$RUN_THEHARVESTER"; do
        if [ "$enabled" = true ]; then
            email_count=$((email_count + 1))
        fi
    done

    if [ "$count" -eq 0 ]; then
        print_error "No tools selected"
        exit 1
    fi

    EMAIL_TOOL_STEPS="$email_count"
    TOTAL_STEPS="$email_count"
}

selected_tools_display() {
    local selected=""
    [ "$RUN_SUBDOMAINS" = true ] && selected="${selected:+$selected,}subdomains"
    [ "$RUN_MAIL" = true ] && selected="${selected:+$selected,}mail"
    [ "$RUN_WEB" = true ] && selected="${selected:+$selected,}web"
    [ "$RUN_WHOIS" = true ] && selected="${selected:+$selected,}whois"
    [ "$RUN_SEARCH" = true ] && selected="${selected:+$selected,}search"
    [ "$RUN_GPG" = true ] && selected="${selected:+$selected,}gpg"
    [ "$RUN_WEBFINDER" = true ] && selected="${selected:+$selected,}webfinder"
    [ "$RUN_GITHUB" = true ] && selected="${selected:+$selected,}github"
    [ "$RUN_EXTRA" = true ] && selected="${selected:+$selected,}extra"
    [ "$RUN_EMAILHARVESTER" = true ] && selected="${selected:+$selected,}emailharvester"
    [ "$RUN_THEHARVESTER" = true ] && selected="${selected:+$selected,}theharvester"
    echo "$selected"
}

selected_subdomain_tools_display() {
    local selected=""
    if [ "$FULL_MODE" = true ]; then
        [ "$RUN_MAIL" = true ] && selected="${selected:+$selected,}mail"
        [ "$RUN_WEB" = true ] && selected="${selected:+$selected,}web"
        [ "$RUN_WHOIS" = true ] && selected="${selected:+$selected,}whois"
        [ "$RUN_SEARCH" = true ] && selected="${selected:+$selected,}search"
        [ "$RUN_GPG" = true ] && selected="${selected:+$selected,}gpg"
        [ "$RUN_WEBFINDER" = true ] && selected="${selected:+$selected,}webfinder"
        [ "$RUN_GITHUB" = true ] && selected="${selected:+$selected,}github"
        [ "$RUN_EXTRA" = true ] && selected="${selected:+$selected,}extra"
        [ "$RUN_EMAILHARVESTER" = true ] && selected="${selected:+$selected,}emailharvester"
        [ "$RUN_THEHARVESTER" = true ] && selected="${selected:+$selected,}theharvester"
    else
        [ "$RUN_WEB" = true ] && selected="${selected:+$selected,}web"
        [ "$RUN_WHOIS" = true ] && selected="${selected:+$selected,}whois"
        [ "$RUN_WEBFINDER" = true ] && selected="${selected:+$selected,}webfinder"
    fi
    if [ -n "$selected" ]; then
        echo "$selected"
    else
        echo "none"
    fi
}

# Function to cleanup temporary files
cleanup() {
    if [ -n "$WEB_ENDPOINT_PID" ]; then
        kill -TERM "$WEB_ENDPOINT_PID" 2>/dev/null || true
        wait "$WEB_ENDPOINT_PID" 2>/dev/null || true
        WEB_ENDPOINT_PID=""
    fi
    if [ -d "$TEMP_DIR" ]; then
        rm -rf "$TEMP_DIR"
    fi
}

# Use the one passwd-resolved VANTAGE Python environment (outside Dropbox).
VENV_DIR="$EMAILGRAB_VENV_DIR"
VENV_BIN="$VENV_DIR/bin"
VENV_PY="$VENV_BIN/python"

# Function to check if virtual environment exists
check_virtual_envs() {
    if [ ! -d "$VENV_DIR" ]; then
        print_error "EmailGrab virtual environment not found at: $VENV_DIR"
        print_error "Please run the setup scripts first:"
        print_error "  ./installer.sh"
        print_error "  ./scripts/setup_whois.sh"
        print_error "  ./scripts/setup_search.sh"
        print_error "  ./scripts/setup_gpg.sh"
        print_error "  ./scripts/setup_emailharvester.sh"
        print_error "  ./scripts/setup_theharvester.sh"
        exit 1
    fi

    if [ ! -x "$VENV_PY" ]; then
        print_error "Python not found in virtual environment: $VENV_PY"
        print_error "Please run the setup scripts first:"
        print_error "  ./installer.sh"
        print_error "  ./scripts/setup_whois.sh"
        print_error "  ./scripts/setup_search.sh"
        print_error "  ./scripts/setup_gpg.sh"
        print_error "  ./scripts/setup_emailharvester.sh"
        print_error "  ./scripts/setup_theharvester.sh"
        exit 1
    fi

    if [ -z "$TIMEOUT_BIN" ]; then
        print_warning "timeout(1) not found; external tools will run unbounded and a"
        print_warning "  network tarpit can stall this run indefinitely"
    fi
}

# Run a tool inside the EmailGrab environment and capture output to a log file.
network_command() {
    if [ "$TOR_ENABLED" = true ]; then
        set -- torproxy "$@"
    fi
    # Nothing that touches the network is allowed to run unbounded.
    if [ -n "$TIMEOUT_BIN" ] && [ "$TOOL_TIMEOUT" != 0 ]; then
        set -- "$TIMEOUT_BIN" -k "$TOOL_KILL_GRACE" "$TOOL_TIMEOUT" "$@"
    fi
    "$@"
}

# Report a timeout as the failure it is, so it can never be mistaken for a
# successful run that happened to find nothing.
note_tool_timeout() {
    local exit_code="$1"
    local label="$2"
    if [ "$exit_code" -eq "$TOOL_TIMEOUT_EXIT" ] || [ "$exit_code" -eq "$TOOL_KILL_EXIT" ]; then
        # print_error, not print_warning: a timeout is a failed collector with
        # incomplete results, and it must stay visible in --silent runs too.
        print_error "$label exceeded the ${TOOL_TIMEOUT}s tool timeout and was terminated"
        return 0
    fi
    return 1
}

# Streaming (non-silent) counterpart of run_tool_with_log: same bound, same
# timeout reporting, but the tool writes straight to the console.
run_tool_streaming() {
    local exit_code
    PATH="$VENV_BIN:$PATH" network_command "$@"
    exit_code=$?
    note_tool_timeout "$exit_code" "$(basename "${2:-$1}")" || true
    return "$exit_code"
}

run_tool_with_log() {
    local log_file="$1"
    local label
    local pid
    local exit_code
    local elapsed=0
    local frame
    shift

    label="$(basename "$1")"
    if [[ "$label" == python* ]] && [ "$#" -ge 2 ]; then
        label="$(basename "$2")"
    fi
    label="${label%.py}"

    if [ "$SILENT" != true ]; then
        PATH="$VENV_BIN:$PATH" network_command "$@" > "$log_file" 2>&1
        exit_code=$?
        note_tool_timeout "$exit_code" "$label" || true
        return "$exit_code"
    fi

    PATH="$VENV_BIN:$PATH" network_command "$@" > "$log_file" 2>&1 &
    pid=$!

    while kill -0 "$pid" 2>/dev/null; do
        case $((elapsed % 4)) in
            0) frame="|" ;;
            1) frame="/" ;;
            2) frame="-" ;;
            *) frame="\\" ;;
        esac
        progress_heartbeat "$frame $label running ${elapsed}s"
        sleep 1
        elapsed=$((elapsed + 1))
    done

    wait "$pid"
    exit_code=$?
    progress_heartbeat "$label finished ${elapsed}s"
    note_tool_timeout "$exit_code" "$label" || true
    return "$exit_code"
}

count_email_file() {
    local file="$1"
    if [ -f "$file" ]; then
        "$VENV_PY" "$SCRIPT_DIR/email_result_merger.py" count "$file" 2>/dev/null || echo 0
    else
        echo 0
    fi
}

count_lines_file() {
    local file="$1"
    if [ -f "$file" ]; then
        awk 'NF {count++} END {print count + 0}' "$file"
    else
        echo 0
    fi
}

# Function to extract domain from URL
extract_domain() {
    normalize_target_hostname "$1"
}

json_quote() {
    "$VENV_PY" -c 'import json, sys; print(json.dumps(sys.argv[1]))' "$1"
}

join_values() {
    local sep="$1"
    shift
    local out=""
    local item
    for item in "$@"; do
        if [ -n "$out" ]; then
            out="${out}${sep}${item}"
        else
            out="$item"
        fi
    done
    printf '%s' "$out"
}

sanitize_target_name() {
    local target="$1"
    local domain
    domain=$(extract_domain "$target")
    printf '%s' "$domain" | tr -c 'A-Za-z0-9._-' '_'
}

normalize_target_hostname() {
    local value="${1,,}"

    if [[ "$value" == *://* ]]; then
        value="${value#*://}"
    fi
    value="${value%%/*}"
    value="${value%%\?*}"
    value="${value%%\#*}"
    value="${value##*@}"

    if [[ "$value" =~ ^\[([^]]+)\](:[0-9]+)?$ ]]; then
        value="${BASH_REMATCH[1]}"
    elif [[ "$value" =~ ^([^:]+):[0-9]+$ ]]; then
        value="${BASH_REMATCH[1]}"
    fi

    while [[ "$value" == *. ]]; do
        value="${value%.}"
    done
    # RFC 6874 encodes an IPv6 scope separator as %25 inside a URL. Keep the
    # canonical hostname form internally and re-encode only when building URLs.
    value="${value//%25/%}"
    printf '%s' "$value"
}

automatic_email_list_name() {
    local hostname safe_name
    hostname="$(normalize_target_hostname "$1")"
    safe_name="$(printf '%s' "$hostname" | tr -c 'A-Za-z0-9._-' '_')"
    while [[ "$safe_name" == .* ]]; do
        safe_name="${safe_name#.}"
    done
    while [[ "$safe_name" == *. ]]; do
        safe_name="${safe_name%.}"
    done
    [ -n "$safe_name" ] || safe_name="target"
    # The publication boundary requires an alphanumeric first character.
    # IPv6 (::1) and IDNs can normalize to names beginning with underscores.
    [[ "$safe_name" =~ ^[A-Za-z0-9] ]] || safe_name="target_${safe_name}"
    printf '%s.emails.txt' "$safe_name"
}

target_belongs_to_original() {
    local target_domain original_domain
    target_domain="$(normalize_target_hostname "$1")"
    original_domain="$(normalize_target_hostname "$2")"

    [ -n "$target_domain" ] && [ -n "$original_domain" ] || return 1
    [ "$target_domain" = "$original_domain" ] || [[ "$target_domain" == *."$original_domain" ]]
}

initialize_automatic_email_lists() {
    local original output_name accumulator
    local -A initialized=()

    mkdir -p -- "$AUTOMATIC_EMAIL_LIST_DIR" || return 1
    for original in "${ORIGINAL_TARGETS[@]}"; do
        output_name="$(automatic_email_list_name "$original")"
        if [[ -n "${initialized[$output_name]+x}" ]]; then
            continue
        fi
        initialized["$output_name"]=1
        accumulator="$AUTOMATIC_EMAIL_LIST_DIR/$output_name"
        : > "$accumulator" || return 1
    done
}

accumulate_target_emails() {
    local target="$1"
    local original output_name accumulator
    local -A appended=()

    [ -f "$TARGET_MERGED_EMAILS_FILE" ] || return 0
    for original in "${ORIGINAL_TARGETS[@]}"; do
        if ! target_belongs_to_original "$target" "$original"; then
            continue
        fi
        output_name="$(automatic_email_list_name "$original")"
        if [[ -n "${appended[$output_name]+x}" ]]; then
            continue
        fi
        appended["$output_name"]=1
        accumulator="$AUTOMATIC_EMAIL_LIST_DIR/$output_name"
        cat -- "$TARGET_MERGED_EMAILS_FILE" >> "$accumulator" || return 1
    done
}

canonical_output_path() {
    local path="$1"
    if command -v realpath >/dev/null 2>&1; then
        realpath -m -- "$path"
    elif command -v readlink >/dev/null 2>&1; then
        readlink -m -- "$path"
    elif [[ "$path" = /* ]]; then
        printf '%s\n' "$path"
    else
        printf '%s/%s\n' "$PWD" "${path#./}"
    fi
}

validate_explicit_output_collision() {
    local requested_path original output_name automatic_path reserved_name
    local -A checked=()

    [ -n "$OUTPUT_FILE" ] || return 0
    requested_path="$(canonical_output_path "$OUTPUT_FILE")" || return 1
    for original in "${ORIGINAL_TARGETS[@]}"; do
        output_name="$(automatic_email_list_name "$original")"
        if [[ -n "${checked[$output_name]+x}" ]]; then
            continue
        fi
        checked["$output_name"]=1
        # Both the plain list and its JSON companion are reserved names.
        for reserved_name in "$output_name" "${output_name%.txt}.json"; do
            automatic_path="$(canonical_output_path "$reserved_name")" || return 1
            if [ "$requested_path" = "$automatic_path" ]; then
                print_error "--output cannot overwrite the automatic email list/report: $reserved_name"
                print_error "Choose another --output path; $reserved_name is reserved for automatic results"
                return 1
            fi
        done
    done
}

write_automatic_email_lists() {
    local original output_name json_name accumulator temp_output
    local -A written=()

    AUTOMATIC_EMAIL_LIST_FILES=()
    for original in "${ORIGINAL_TARGETS[@]}"; do
        output_name="$(automatic_email_list_name "$original")"
        if [[ -n "${written[$output_name]+x}" ]]; then
            continue
        fi
        written["$output_name"]=1
        accumulator="$AUTOMATIC_EMAIL_LIST_DIR/$output_name"

        if [ -L "$output_name" ] || { [ -e "$output_name" ] && [ ! -f "$output_name" ]; }; then
            print_error "Refusing to replace non-regular automatic email list: $output_name"
            return 1
        fi

        temp_output="$(mktemp ".${output_name}.tmp.XXXXXX")" || return 1
        if [ -s "$accumulator" ]; then
            if ! LC_ALL=C sort -u -- "$accumulator" > "$temp_output"; then
                rm -f -- "$temp_output"
                return 1
            fi
        else
            : > "$temp_output"
        fi
        if ! mv -f -- "$temp_output" "$output_name"; then
            rm -f -- "$temp_output"
            return 1
        fi
        AUTOMATIC_EMAIL_LIST_FILES+=("$output_name")
        print_success "Email-only list written to $output_name"

        # Always emit a JSON companion report alongside the plain list.
        json_name="${output_name%.txt}.json"
        if [ -L "$json_name" ] || { [ -e "$json_name" ] && [ ! -f "$json_name" ]; }; then
            print_error "Refusing to replace non-regular automatic email report: $json_name"
            return 1
        fi
        if ! write_automatic_email_json "$original" "$output_name" "$json_name"; then
            print_error "Failed to write JSON email report: $json_name"
            return 1
        fi
        AUTOMATIC_EMAIL_LIST_FILES+=("$json_name")
        print_success "Email report (JSON) written to $json_name"
    done
}

# Build the per-target JSON report (emails + source attribution) that always
# accompanies the plain <target>.emails.txt list.
write_automatic_email_json() {
    local original="$1"
    local emails_file="$2"
    local json_name="$3"
    local temp_json sources_arg=()

    temp_json="$(mktemp ".${json_name}.tmp.XXXXXX")" || return 1
    # The global merged source map (email -> [tools]) exists by this point; use
    # it to attribute sources when available.
    if [ -f "$EMAIL_SOURCE_MAP_FILE" ]; then
        sources_arg=(--sources "$EMAIL_SOURCE_MAP_FILE")
    fi

    if ! "$VENV_PY" "$SCRIPT_DIR/email_result_merger.py" render-json \
        --emails "$emails_file" \
        --target "$original" \
        "${sources_arg[@]}" \
        --output "$temp_json"; then
        rm -f -- "$temp_json"
        return 1
    fi
    if ! mv -f -- "$temp_json" "$json_name"; then
        rm -f -- "$temp_json"
        return 1
    fi
}

build_targets_display() {
    # shellcheck disable=SC2034  # consumed elsewhere / reserved for multi-target display
    TARGETS_DISPLAY="$(join_values ", " "${TARGETS[@]}")"
}

build_original_targets_display() {
    ORIGINAL_TARGETS_DISPLAY="$(join_values ", " "${ORIGINAL_TARGETS[@]}")"
}

append_unique_line() {
    local file="$1"
    local value="$2"
    [ -z "$value" ] && return
    if [ ! -f "$file" ] || ! grep -Fxq "$value" "$file"; then
        printf '%s\n' "$value" >> "$file"
    fi
}

load_targets_from_file() {
    TARGETS=()
    if [ -f "$EMAIL_SCAN_TARGETS_FILE" ]; then
        while IFS= read -r target; do
            [ -z "$target" ] && continue
            TARGETS+=("$target")
        done < "$EMAIL_SCAN_TARGETS_FILE"
    fi
    TARGET_COUNT="${#TARGETS[@]}"
    build_targets_display
}

is_original_scan_target() {
    local target="$1"
    local target_domain original original_domain
    target_domain=$(extract_domain "$target")

    for original in "${ORIGINAL_TARGETS[@]}"; do
        original_domain=$(extract_domain "$original")
        if [ "$target_domain" = "$original_domain" ]; then
            return 0
        fi
    done

    return 1
}

should_run_tool_for_target() {
    local target="$1"
    local tool="$2"

    if is_original_scan_target "$target"; then
        return 0
    fi

    if [ "$FULL_MODE" = true ]; then
        return 0
    fi

    case "$tool" in
        web|whois|webfinder)
            return 0
            ;;
        *)
            return 1
            ;;
    esac
}

target_tool_step_count() {
    local target="$1"
    local count=0

    [ "$RUN_MAIL" = true ] && should_run_tool_for_target "$target" mail && count=$((count + 1))
    [ "$RUN_WEB" = true ] && should_run_tool_for_target "$target" web && count=$((count + 1))
    [ "$RUN_WHOIS" = true ] && should_run_tool_for_target "$target" whois && count=$((count + 1))
    [ "$RUN_SEARCH" = true ] && should_run_tool_for_target "$target" search && count=$((count + 1))
    [ "$RUN_GPG" = true ] && should_run_tool_for_target "$target" gpg && count=$((count + 1))
    [ "$RUN_WEBFINDER" = true ] && should_run_tool_for_target "$target" webfinder && count=$((count + 1))
    [ "$RUN_GITHUB" = true ] && should_run_tool_for_target "$target" github && count=$((count + 1))
    [ "$RUN_EXTRA" = true ] && should_run_tool_for_target "$target" extra && count=$((count + 1))
    [ "$RUN_EMAILHARVESTER" = true ] && should_run_tool_for_target "$target" emailharvester && count=$((count + 1))
    [ "$RUN_THEHARVESTER" = true ] && should_run_tool_for_target "$target" theharvester && count=$((count + 1))

    echo "$count"
}

total_target_tool_steps() {
    local total=0
    local target

    for target in "${TARGETS[@]}"; do
        total=$((total + $(target_tool_step_count "$target")))
    done

    echo "$total"
}

total_new_subdomain_tool_steps() {
    local total=0
    local target

    for target in "${TARGETS[@]}"; do
        if ! is_original_scan_target "$target"; then
            total=$((total + $(target_tool_step_count "$target")))
        fi
    done

    echo "$total"
}

detect_subdomain_tool() {
    SUBDOMAIN_TOOL_CMD=""
    SUBDOMAIN_TOOL_NAME=""
    if [ -n "$DOMAINSCAN_BIN" ] && [ -x "$DOMAINSCAN_BIN" ]; then
        SUBDOMAIN_TOOL_CMD="$DOMAINSCAN_BIN"
        SUBDOMAIN_TOOL_NAME="domainscan"
    elif [ -n "$SUBDOMAIN_BIN" ] && [ -x "$SUBDOMAIN_BIN" ]; then
        SUBDOMAIN_TOOL_CMD="$SUBDOMAIN_BIN"
        SUBDOMAIN_TOOL_NAME="subdomain"
    fi
}

load_local_domainscan_reports() {
    # shellcheck disable=SC2178  # nameref intentionally points to caller array
    local -n destination_array="$1"
    local report

    destination_array=()
    [ -d "$INVOCATION_DIR" ] || return
    while IFS= read -r -d '' report; do
        destination_array+=("$report")
    done < <(
        find "$INVOCATION_DIR" -maxdepth 1 -type f \
            \( -iname '*.json' -o -iname '*.txt' \) \
            -print0 2>/dev/null
    )
}

parse_valid_domainscan_reports() {
    local domain="$1"
    local output_file="$2"
    local log_file="$3"
    shift 3

    [ "$#" -gt 0 ] || return 3
    "$VENV_PY" "$SCRIPT_DIR/subdomain_result_parser.py" \
        "$domain" "$@" \
        --output "$output_file" \
        --validated-reports > "$log_file" 2>&1
}

run_subdomain_discovery() {
    local target="$1"
    local index="$2"
    local domain safe_target work_dir raw_file parsed_file log_file parser_log
    local parse_source exit_code count persistent_txt persistent_json
    local validated_report=false
    local -a cached_reports=()

    domain=$(extract_domain "$target")
    safe_target="$(sanitize_target_name "$domain")"
    work_dir="$TEMP_DIR/subdomain_${index}_${safe_target}"
    raw_file="$work_dir/raw_subdomains.txt"
    parsed_file="$work_dir/subdomains.txt"
    log_file="$work_dir/subdomain_scan.log"
    parser_log="$work_dir/domainscan_report_parser.log"
    mkdir -p "$work_dir"

    # Full mode treats a valid same-target report as authoritative, including
    # a valid report with zero results. Content validation prevents unrelated
    # JSON/TXT files (including EmailGrab's email lists) from suppressing the
    # scanner.
    if [ "$FULL_MODE" = true ]; then
        load_local_domainscan_reports cached_reports
        if [ "${#cached_reports[@]}" -gt 0 ] && \
            parse_valid_domainscan_reports "$domain" "$parsed_file" "$parser_log" \
                "${cached_reports[@]}"; then
            count=$(count_lines_file "$parsed_file")
            if [ -z "$SUBDOMAIN_TOOL_CMD" ]; then
                SUBDOMAIN_TOOL_NAME="domainscan-report"
            fi
            print_status "Using an existing same-target domainscan report from $INVOCATION_DIR"
            if [ "$count" -gt 0 ]; then
                print_success "Domainscan report supplied $count subdomain(s) for $domain"
            else
                print_warning "Domainscan report contains no subdomains for $domain"
            fi
            printf '%s\t%s\t%s\t%s\n' \
                "$domain" "$count" "domainscan-report" "$parsed_file" >> "$SUBDOMAIN_SUMMARY_FILE"
            return
        fi
    fi

    if [ -z "$SUBDOMAIN_TOOL_CMD" ]; then
        print_warning "Private subdomain worker is unavailable; skipping subdomain discovery for $domain"
        printf '%s\t0\tunavailable\t%s\n' "$domain" "" >> "$SUBDOMAIN_SUMMARY_FILE"
        return
    fi

    print_header "🔎 Running Subdomain Discovery for $domain..."
    if [ "$VERBOSE" = true ]; then
        print_status "Using $SUBDOMAIN_TOOL_CMD --output $raw_file"
    fi

    if [ "$FULL_MODE" = true ] && [ "$SUBDOMAIN_TOOL_NAME" = domainscan ]; then
        # domainscan's own naming is <domain>.domains.txt/.json; write exactly
        # that so a report EmailGrab creates is the same file the documented
        # reuse path (and domainscan itself) looks for. Reports written under
        # the older domains.<target>.* spelling are still picked up, because
        # the reuse scan validates report content rather than file names.
        persistent_txt="$INVOCATION_DIR/${safe_target}.domains.txt"
        persistent_json="$INVOCATION_DIR/${safe_target}.domains.json"
        if [ "$VERBOSE" = true ]; then
            print_status "Writing reusable reports: $persistent_txt and $persistent_json"
        fi
        (
            cd "$INVOCATION_DIR" || exit 125
            run_tool_with_log "$log_file" \
                "$SUBDOMAIN_TOOL_CMD" "$domain" \
                --txt "$persistent_txt" --json "$persistent_json"
        )
        exit_code=$?

        load_local_domainscan_reports cached_reports
        if [ "${#cached_reports[@]}" -gt 0 ] && \
            parse_valid_domainscan_reports "$domain" "$parsed_file" "$parser_log" \
                "${cached_reports[@]}"; then
            validated_report=true
            parse_source="$parsed_file"
        else
            parse_source="$persistent_txt"
        fi
    else
        run_tool_with_log "$log_file" "$SUBDOMAIN_TOOL_CMD" "$domain" --output "$raw_file"
        exit_code=$?
        parse_source="$raw_file"
    fi

    if [ "$validated_report" != true ]; then
        if [ ! -s "$parse_source" ]; then
            parse_source="$log_file"
        fi
        "$VENV_PY" "$SCRIPT_DIR/subdomain_result_parser.py" \
            "$domain" "$parse_source" --output "$parsed_file" >/dev/null 2>&1 || true
    fi
    count=$(count_lines_file "$parsed_file")

    if [ "$exit_code" -ne 0 ]; then
        print_warning "$SUBDOMAIN_TOOL_NAME failed for $domain (exit code $exit_code); using any parseable output"
    fi
    if [ "$count" -gt 0 ] && [ "$exit_code" -eq 0 ]; then
        print_success "Subdomain discovery found $count subdomain(s) for $domain"
    elif [ "$count" -gt 0 ]; then
        # Salvaged from a run that failed or timed out: real results, but not a
        # complete list, so they are never announced as a clean success.
        print_warning "Subdomain discovery salvaged $count partial subdomain(s) for $domain"
    else
        print_warning "Subdomain discovery found no subdomains for $domain"
    fi

    printf '%s\t%s\t%s\t%s\n' "$domain" "$count" "$SUBDOMAIN_TOOL_NAME" "$parsed_file" >> "$SUBDOMAIN_SUMMARY_FILE"
}

expand_targets_with_subdomains() {
    local original index parsed_file subdomain

    : > "$EMAIL_SCAN_TARGETS_FILE"
    : > "$DISCOVERED_SUBDOMAINS_FILE"
    : > "$SUBDOMAIN_SUMMARY_FILE"

    if [ "$RUN_SUBDOMAINS" = true ]; then
        detect_subdomain_tool
    else
        SUBDOMAIN_TOOL_CMD=""
        SUBDOMAIN_TOOL_NAME="disabled"
    fi

    index=1
    for original in "${ORIGINAL_TARGETS[@]}"; do
        append_unique_line "$EMAIL_SCAN_TARGETS_FILE" "$original"
        if [ "$RUN_SUBDOMAINS" = true ]; then
            run_subdomain_discovery "$original" "$index"
            parsed_file="$(awk -F'\t' -v target="$(extract_domain "$original")" '$1 == target {print $4}' "$SUBDOMAIN_SUMMARY_FILE" | tail -n 1)"
            if [ -n "$parsed_file" ] && [ -f "$parsed_file" ]; then
                local accepted=0 skipped=0
                while IFS= read -r subdomain; do
                    [ -z "$subdomain" ] && continue
                    append_unique_line "$DISCOVERED_SUBDOMAINS_FILE" "$subdomain"
                    if [ "$MAX_SUBDOMAIN_TARGETS" -gt 0 ] \
                        && [ "$accepted" -ge "$MAX_SUBDOMAIN_TARGETS" ]; then
                        skipped=$((skipped + 1))
                        continue
                    fi
                    append_unique_line "$EMAIL_SCAN_TARGETS_FILE" "$subdomain"
                    accepted=$((accepted + 1))
                done < "$parsed_file"
                if [ "$skipped" -gt 0 ]; then
                    print_warning "Subdomain rescan capped at ${MAX_SUBDOMAIN_TARGETS} host(s) for ${original}; ${skipped} further discovered subdomain(s) are recorded but not rescanned (raise EMAILGRAB_MAX_SUBDOMAIN_TARGETS, or 0 to disable)"
                fi
            fi
            progress_update discovery
        fi
        index=$((index + 1))
    done

    SUBDOMAIN_COUNT=$(count_lines_file "$DISCOVERED_SUBDOMAINS_FILE")
    load_targets_from_file
}

use_target_work_subdir() {
    if [ "$RUN_SUBDOMAINS" = true ] || [ "$TARGET_COUNT" -gt 1 ]; then
        return 0
    fi
    return 1
}

reset_target_stats() {
    WEB_EMAILS_COUNT=0
    WHOIS_EMAILS_COUNT=0
    SEARCH_EMAILS_COUNT=0
    GPG_EMAILS_COUNT=0
    WEBFINDER_EMAILS_COUNT=0
    GITHUB_EMAILS_COUNT=0
    EXTRA_EMAILS_COUNT=0
    EMAILHARVESTER_EMAILS_COUNT=0
    THEHARVESTER_EMAILS_COUNT=0
    TOTAL_EMAILS_COUNT=0
    UNIQUE_EMAILS_COUNT=0
    MAILSERVER_COUNT=0
    MAILSERVER_HOSTS=()
}

prepare_target_workspace() {
    local target="$1"
    local index="$2"
    local safe_target
    safe_target="$(sanitize_target_name "$target")"

    if use_target_work_subdir; then
        TARGET_WORK_DIR="$TEMP_DIR/target_${index}_${safe_target}"
    else
        TARGET_WORK_DIR="$TEMP_DIR"
    fi
    mkdir -p "$TARGET_WORK_DIR"

    WEB_EMAILS_FILE="$TARGET_WORK_DIR/web_emails.txt"
    WHOIS_EMAILS_FILE="$TARGET_WORK_DIR/whois_emails.txt"
    SEARCH_EMAILS_FILE="$TARGET_WORK_DIR/search_emails.txt"
    WEBFINDER_EMAILS_FILE="$TARGET_WORK_DIR/webfinder_emails.txt"
    GITHUB_EMAILS_FILE="$TARGET_WORK_DIR/github_emails.txt"
    EXTRA_EMAILS_FILE="$TARGET_WORK_DIR/extra_emails.txt"
    MAILSERVER_RECON_FILE="$TARGET_WORK_DIR/mailserver_recon.txt"
    TARGET_MERGED_EMAILS_FILE="$TARGET_WORK_DIR/merged_emails.txt"
    TARGET_EMAIL_SOURCE_MAP_FILE="$TARGET_WORK_DIR/email_sources.json"
    TARGET_MERGE_SUMMARY_FILE="$TARGET_WORK_DIR/merge_summary.env"
}

source_label_for_target() {
    local target="$1"
    local source="$2"
    local domain
    domain=$(extract_domain "$target")
    if [ "$RUN_SUBDOMAINS" = true ] || [ "$TARGET_COUNT" -gt 1 ]; then
        printf '%s/%s' "$domain" "$source"
    else
        printf '%s' "$source"
    fi
}

add_current_target_final_sources() {
    local target="$1"
    FINAL_SOURCE_ARGS+=(
        --source "$(source_label_for_target "$target" "Web")=$WEB_EMAILS_FILE"
        --source "$(source_label_for_target "$target" "Whois")=$WHOIS_EMAILS_FILE"
        --source "$(source_label_for_target "$target" "Search")=$SEARCH_EMAILS_FILE"
        --source "$(source_label_for_target "$target" "GPG")=$TARGET_WORK_DIR/gpg_emails.txt"
        --source "$(source_label_for_target "$target" "WebFinder")=$WEBFINDER_EMAILS_FILE"
        --source "$(source_label_for_target "$target" "GitHub")=$GITHUB_EMAILS_FILE"
        --source "$(source_label_for_target "$target" "Extra")=$EXTRA_EMAILS_FILE"
        --source "$(source_label_for_target "$target" "EmailHarvester")=$TARGET_WORK_DIR/emailharvester_emails.txt"
        --source "$(source_label_for_target "$target" "TheHarvester")=$TARGET_WORK_DIR/theharvester_emails.txt"
    )
}

merge_current_target_emails() {
    "$VENV_PY" "$SCRIPT_DIR/email_result_merger.py" merge \
        --source "Web=$WEB_EMAILS_FILE" \
        --source "Whois=$WHOIS_EMAILS_FILE" \
        --source "Search=$SEARCH_EMAILS_FILE" \
        --source "GPG=$TARGET_WORK_DIR/gpg_emails.txt" \
        --source "WebFinder=$WEBFINDER_EMAILS_FILE" \
        --source "GitHub=$GITHUB_EMAILS_FILE" \
        --source "Extra=$EXTRA_EMAILS_FILE" \
        --source "EmailHarvester=$TARGET_WORK_DIR/emailharvester_emails.txt" \
        --source "TheHarvester=$TARGET_WORK_DIR/theharvester_emails.txt" \
        --output-emails "$TARGET_MERGED_EMAILS_FILE" \
        --output-sources "$TARGET_EMAIL_SOURCE_MAP_FILE" \
        --summary "$TARGET_MERGE_SUMMARY_FILE"

    # shellcheck disable=SC1090
    . "$TARGET_MERGE_SUMMARY_FILE"
}

append_target_summary() {
    local target="$1"
    local total="$2"
    local unique="$3"
    local mail_hosts
    mail_hosts="$(join_values ";" "${MAILSERVER_HOSTS[@]}")"

    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
        "$target" \
        "$WEB_EMAILS_COUNT" \
        "$WHOIS_EMAILS_COUNT" \
        "$SEARCH_EMAILS_COUNT" \
        "$GPG_EMAILS_COUNT" \
        "$WEBFINDER_EMAILS_COUNT" \
        "$GITHUB_EMAILS_COUNT" \
        "$EXTRA_EMAILS_COUNT" \
        "$EMAILHARVESTER_EMAILS_COUNT" \
        "$THEHARVESTER_EMAILS_COUNT" \
        "$total" \
        "$unique" \
        "$mail_hosts" >> "$TARGET_SUMMARY_FILE"
}

append_mailserver_recon_for_target() {
    local target="$1"

    {
        echo "Target: $target"
        echo "----------------------------------------"
        if [ -f "$MAILSERVER_RECON_FILE" ] && [ -s "$MAILSERVER_RECON_FILE" ]; then
            cat "$MAILSERVER_RECON_FILE"
        else
            echo "No mail server information available"
        fi
        echo ""
    } >> "$ALL_MAILSERVER_RECON_FILE"
}

add_current_counts_to_aggregate() {
    local target="$1"
    local host
    local domain
    domain=$(extract_domain "$target")

    AGG_WEB_EMAILS_COUNT=$((AGG_WEB_EMAILS_COUNT + WEB_EMAILS_COUNT))
    AGG_WHOIS_EMAILS_COUNT=$((AGG_WHOIS_EMAILS_COUNT + WHOIS_EMAILS_COUNT))
    AGG_SEARCH_EMAILS_COUNT=$((AGG_SEARCH_EMAILS_COUNT + SEARCH_EMAILS_COUNT))
    AGG_GPG_EMAILS_COUNT=$((AGG_GPG_EMAILS_COUNT + GPG_EMAILS_COUNT))
    AGG_WEBFINDER_EMAILS_COUNT=$((AGG_WEBFINDER_EMAILS_COUNT + WEBFINDER_EMAILS_COUNT))
    AGG_GITHUB_EMAILS_COUNT=$((AGG_GITHUB_EMAILS_COUNT + GITHUB_EMAILS_COUNT))
    AGG_EXTRA_EMAILS_COUNT=$((AGG_EXTRA_EMAILS_COUNT + EXTRA_EMAILS_COUNT))
    AGG_EMAILHARVESTER_EMAILS_COUNT=$((AGG_EMAILHARVESTER_EMAILS_COUNT + EMAILHARVESTER_EMAILS_COUNT))
    AGG_THEHARVESTER_EMAILS_COUNT=$((AGG_THEHARVESTER_EMAILS_COUNT + THEHARVESTER_EMAILS_COUNT))
    AGG_MAILSERVER_COUNT=$((AGG_MAILSERVER_COUNT + MAILSERVER_COUNT))

    for host in "${MAILSERVER_HOSTS[@]}"; do
        if [ "$TARGET_COUNT" -gt 1 ]; then
            ALL_MAILSERVER_HOSTS+=("$domain:$host")
        else
            ALL_MAILSERVER_HOSTS+=("$host")
        fi
    done
}

# Detect an available DNS resolver tool (preference order: dig, host, nslookup)
detect_resolver() {
    if command -v dig >/dev/null 2>&1; then
        RESOLVER="dig"
    elif command -v host >/dev/null 2>&1; then
        RESOLVER="host"
    elif command -v nslookup >/dev/null 2>&1; then
        RESOLVER="nslookup"
    else
        RESOLVER=""
    fi
}

# Resolve the MX (mail server) hostnames for a domain, one per line, no trailing dot
get_mx_hosts() {
    local domain="$1"
    case "$RESOLVER" in
        dig)
            network_command dig +short MX "$domain" 2>/dev/null \
                | awk '{print $NF}' | sed 's/\.$//' | grep -v '^$'
            ;;
        host)
            network_command host -t MX "$domain" 2>/dev/null \
                | awk '/mail is handled by/ {print $NF}' | sed 's/\.$//'
            ;;
        nslookup)
            network_command nslookup -query=MX "$domain" 2>/dev/null \
                | awk '/mail exchanger/ {print $NF}' | sed 's/\.$//'
            ;;
    esac
}

# Resolve the first IPv4 address for a hostname
resolve_host_ip() {
    local host="$1"
    case "$RESOLVER" in
        dig)
            network_command dig +short A "$host" 2>/dev/null | grep -E '^[0-9]+\.[0-9.]+$' | head -n1
            ;;
        host)
            network_command host "$host" 2>/dev/null | awk '/has address/ {print $NF; exit}'
            ;;
        nslookup)
            network_command nslookup "$host" 2>/dev/null \
                | awk '/^Name:/{f=1} f&&/^Address: /{print $2; exit}'
            ;;
    esac
}

# Function to resolve the domain's mail server(s) and port-scan typical email ports
run_mailserver_recon() {
    local target="$1"
    local domain
    domain=$(extract_domain "$target")

    print_header "🛰️  Resolving mail server and scanning email ports..."

    : > "$MAILSERVER_RECON_FILE"
    MAILSERVER_COUNT=0
    MAILSERVER_HOSTS=()

    detect_resolver
    if [ -z "$RESOLVER" ]; then
        print_warning "No DNS resolver found (install dig, host, or nslookup); skipping mail server recon"
        echo "No DNS resolver tool (dig/host/nslookup) available." >> "$MAILSERVER_RECON_FILE"
        return
    fi

    if [ "$VERBOSE" = true ]; then
        print_status "Resolving MX records for $domain via $RESOLVER"
    fi

    {
        echo "Mail Server Recon for: $domain"
        echo "DNS resolver used: $RESOLVER"
        echo "Ports scanned: $MAIL_PORTS_HUMAN"
        echo ""
    } >> "$MAILSERVER_RECON_FILE"

    local mx_hosts
    mx_hosts=$(get_mx_hosts "$domain")

    if [ -z "$mx_hosts" ]; then
        print_warning "No MX (mail server) records found for $domain"
        echo "No MX records found for $domain." >> "$MAILSERVER_RECON_FILE"
        return
    fi

    local nmap_bin=""
    nmap_bin="$(resolve_nmap_bin || true)"
    if [ -n "$nmap_bin" ]; then
        :
    else
        print_warning "Nmap is unavailable or has an unreadable version; listing mail servers without port scan"
        echo "(Nmap unavailable -- port scan skipped)" >> "$MAILSERVER_RECON_FILE"
        echo "" >> "$MAILSERVER_RECON_FILE"
    fi

    local host ip
    while IFS= read -r host; do
        [ -z "$host" ] && continue
        MAILSERVER_HOSTS+=("$host")
        MAILSERVER_COUNT=$((MAILSERVER_COUNT + 1))
        ip=$(resolve_host_ip "$host")

        {
            echo "----------------------------------------"
            echo "Mail server: $host"
            echo "Resolved IP: ${ip:-unresolved}"
        } >> "$MAILSERVER_RECON_FILE"

        if [ "$VERBOSE" = true ]; then
            print_status "Mail server: $host (${ip:-unresolved})"
        fi

        if [ -n "$nmap_bin" ]; then
            # -Pn skips host discovery, -sT TCP connect scan works without root,
            # --open limits reporting to open ports only. Keep just the port lines
            # (drop the header and any closed/filtered entries).
            local open_ports
            echo "Open ports:" >> "$MAILSERVER_RECON_FILE"
            open_ports="$(network_command "$nmap_bin" -Pn -sT --open -p "$MAIL_PORTS" "$host" 2>/dev/null \
                | grep -E '^[0-9]+/tcp[[:space:]]+open')"
            if [ -n "$open_ports" ]; then
                echo "$open_ports" >> "$MAILSERVER_RECON_FILE"
            else
                echo "  (no open ports)" >> "$MAILSERVER_RECON_FILE"
            fi
        fi
        echo "" >> "$MAILSERVER_RECON_FILE"
    done <<< "$mx_hosts"

    print_success "Mail server recon found $MAILSERVER_COUNT mail server(s)"
}

# Resolve Nmap once through the common runtime precedence: EmailGrab-specific
# override, suite-wide override, then PATH. An explicitly empty override
# disables Nmap. Every candidate must be executable and expose a readable Nmap
# version; a stale or unrelated executable called "nmap" is rejected.
resolve_nmap_bin() {
    local candidate="" path="" first_line=""

    if [ "${EMAILGRAB_NMAP_BIN+x}" = x ]; then
        candidate="$EMAILGRAB_NMAP_BIN"
        [ -n "$candidate" ] || return 1
    elif [ "${INFRA_NMAP_BIN+x}" = x ]; then
        candidate="$INFRA_NMAP_BIN"
        [ -n "$candidate" ] || return 1
    else
        if [ "$EMAILGRAB_NMAP_POLICY_AVAILABLE" -eq 1 ] &&
           vantage_nmap_select_best; then
            printf '%s\n' "$VANTAGE_NMAP_SELECTED_BIN"
            return 0
        fi
        candidate=nmap
    fi

    if [[ "$candidate" == */* ]]; then
        path="$candidate"
    else
        path="$(command -v -- "$candidate" 2>/dev/null || true)"
    fi
    [ -n "$path" ] && [ -x "$path" ] && [ ! -d "$path" ] || return 1
    if [ "$EMAILGRAB_NMAP_POLICY_AVAILABLE" -eq 1 ]; then
        vantage_nmap_extract_version "$path" >/dev/null 2>&1 || return 1
    else
        first_line="$("$path" --version 2>/dev/null | sed -n '1p')" || return 1
        [[ "$first_line" =~ ^Nmap[[:space:]]version[[:space:]][0-9]+([.][0-9]+)+([[:space:]]|$) ]] || return 1
    fi
    printf '%s\n' "$path"
}

# Kept as a compatibility surface for local callers/tests; both web and mail
# now use the exact same resolver.
resolve_web_nmap_bin() {
    resolve_nmap_bin
}

# Parse one or more reports into a TSV of open TCP ports. Exit status 0 means a
# valid matching report was found, even if its port list is empty. Exit status
# 3 means none of the reports belongs to the requested target.
parse_web_scan_reports() {
    local target="$1"
    local output_file="$2"
    local log_file="$3"
    shift 3

    rm -f -- "$output_file"
    [ "$#" -gt 0 ] || return 3

    "$VENV_PY" "$SCRIPT_DIR/web_service_discovery.py" parse \
        --target "$target" \
        --output "$output_file" \
        "$@" > "$log_file" 2>&1
}

# Find reports only in the directory from which EmailGrab was launched. Both
# the Nmap-style *.portscan reports and timestamped SA-TCP-INF reports are
# supported. The parser verifies their structure, scan type, and internal
# target, so filenames are never trusted as proof that a cache entry belongs to
# this host.
load_local_portscan_reports() {
    # shellcheck disable=SC2178  # nameref intentionally points to caller array
    local -n destination_array="$1"
    local report

    destination_array=()
    [ -d "$INVOCATION_DIR" ] || return
    while IFS= read -r -d '' report; do
        destination_array+=("$report")
    done < <(
        find "$INVOCATION_DIR" -maxdepth 1 -type f \
            \( -iname '*.json' -o -iname '*.html' -o -iname '*.htm' \) \
            -print0 2>/dev/null
    )
}

# Discover all open TCP ports for one hostname. Report reuse happens before
# scanner detection, and a valid empty report deliberately returns success so
# neither portscan nor Nmap is run again.
discover_web_open_ports() {
    local target="$1"
    local output_file="$2"
    local domain
    local parse_log="$TARGET_WORK_DIR/web_report_parser.log"
    local portscan_log="$TARGET_WORK_DIR/web_portscan.log"
    local nmap_log="$TARGET_WORK_DIR/web_nmap.log"
    local nmap_xml="$TARGET_WORK_DIR/web_nmap.xml"
    local scan_exit=0
    local nmap_bin=""
    local -a reports=()
    local -a nmap_args=()

    domain="$(normalize_target_hostname "$target")"
    : > "$output_file"
    if [ -z "$domain" ] || [[ "$domain" == -* ]]; then
        print_warning "Cannot derive a safe hostname for web port discovery: $target"
        return 1
    fi

    load_local_portscan_reports reports
    if [ "${#reports[@]}" -gt 0 ]; then
        if parse_web_scan_reports "$domain" "$output_file" "$parse_log" "${reports[@]}"; then
            print_status "Using an existing same-target portscan report from $INVOCATION_DIR"
            return 0
        fi
    fi

    if [ -n "$PORTSCAN_BIN" ] && [ -x "$PORTSCAN_BIN" ]; then
        print_status "Scanning common web-facing TCP ports with $PORTSCAN_BIN (preferred)"
        (
            cd "$INVOCATION_DIR" || exit 125
            run_tool_with_log "$portscan_log" \
                "$PORTSCAN_BIN" "$domain" \
                --tcp-scanner "${WEB_PORT_SCAN_ARGS[@]}" --tcp-output-dir "$INVOCATION_DIR"
        )
        scan_exit=$?

        # Portscan normally writes both formats in the invocation directory.
        # Parse any matching report even when the scanner returned non-zero,
        # because a complete report may still have been produced.
        load_local_portscan_reports reports
        if [ "${#reports[@]}" -gt 0 ] && \
            parse_web_scan_reports "$domain" "$output_file" "$parse_log" "${reports[@]}"; then
            print_status "Using the portscan report generated for $domain"
            return 0
        fi

        print_warning "portscan did not produce a valid report for $domain (exit code $scan_exit); trying nmap"
    fi

    nmap_bin="$(resolve_nmap_bin || true)"
    if [ -z "$nmap_bin" ]; then
        print_warning "No matching portscan report, private portscan worker, or validated managed Nmap; crawling the default web endpoints only"
        return 1
    fi

    nmap_args=(-Pn -sT --open -p "$WEB_PORT_NMAP_SPEC" -oX "$nmap_xml")
    if [[ "$domain" == *:* ]]; then
        nmap_args=(-6 "${nmap_args[@]}")
    fi
    nmap_args+=("$domain")

    print_status "Scanning common web-facing TCP ports with nmap fallback"
    run_tool_with_log "$nmap_log" "$nmap_bin" "${nmap_args[@]}"
    scan_exit=$?

    if [ -f "$nmap_xml" ] && \
        parse_web_scan_reports "$domain" "$output_file" "$parse_log" "$nmap_xml"; then
        return 0
    fi

    print_warning "nmap did not produce a usable scan for $domain (exit code $scan_exit); crawling the default web endpoints only"
    return 1
}

append_baseline_web_endpoints() {
    local target="$1"
    local output_file="$2"
    local domain="$3"
    local authority="$domain"
    local lowered_target="${target,,}"
    local supplied_authority=""
    local explicit_target=""
    local after_scheme=""
    local scheme=""
    local root_authority=""
    local root_port=""
    local default_port=""

    if [[ "$domain" == *:* ]]; then
        authority="[${domain//%/%25}]"
    fi

    # Preserve an explicitly supplied URL (including path or nonstandard port).
    if [[ "$lowered_target" == http://* || "$lowered_target" == https://* ]]; then
        scheme="${lowered_target%%://*}"
        after_scheme="${target#*://}"
        explicit_target="$scheme://$after_scheme"
        root_authority="${after_scheme%/}"
        # Canonicalize a URL that contains only an authority (and an optional
        # root slash) so hostname case/default-port spelling cannot create a
        # duplicate endpoint job. URLs with paths or queries stay untouched.
        if [[ "$root_authority" != */* && "$root_authority" != *\?* && \
              "$root_authority" != *\#* ]]; then
            root_authority="${root_authority##*@}"
            if [[ "$root_authority" =~ ^\[[^]]+\]:([0-9]+)$ ]]; then
                root_port="${BASH_REMATCH[1]}"
            elif [[ "$root_authority" =~ ^[^:]+:([0-9]+)$ ]]; then
                root_port="${BASH_REMATCH[1]}"
            fi
            [ "$scheme" = https ] && default_port=443 || default_port=80
            explicit_target="$scheme://$authority"
            if [ -n "$root_port" ] && [ "$root_port" -ne "$default_port" ]; then
                explicit_target="$explicit_target:$root_port"
            fi
        fi
        append_unique_line "$output_file" "$explicit_target"
    else
        supplied_authority="${target%%/*}"
        supplied_authority="${supplied_authority%%\?*}"
        supplied_authority="${supplied_authority%%\#*}"
        if [[ "$supplied_authority" =~ ^\[[^]]+\]:[0-9]+$ || \
              "$supplied_authority" =~ ^[^:]+:[0-9]+$ ]]; then
            append_unique_line "$output_file" "https://$supplied_authority"
            append_unique_line "$output_file" "http://$supplied_authority"
        fi
    fi

    # These retain EmailGrab's historical default-port crawling even when no
    # scanner or cached report is available.
    append_unique_line "$output_file" "https://$authority"
    append_unique_line "$output_file" "http://$authority"
}

# Build the exact URL list consumed by the directory/email crawler. Every open
# port is tested with both schemes; service names are hints only and never an
# inclusion filter.
discover_web_crawl_endpoints() {
    local target="$1"
    local endpoints_file="$2"
    local domain
    local ports_file="$TARGET_WORK_DIR/web_open_ports.tsv"
    local probed_file="$TARGET_WORK_DIR/web_confirmed_endpoints.txt"
    local probe_log="$TARGET_WORK_DIR/web_service_probe.log"
    local endpoint
    local endpoint_count=0

    domain="$(normalize_target_hostname "$target")"
    : > "$endpoints_file"
    [ -n "$domain" ] || return 1

    append_baseline_web_endpoints "$target" "$endpoints_file" "$domain"
    discover_web_open_ports "$domain" "$ports_file" || true

    : > "$probed_file"
    if [ -s "$ports_file" ]; then
        if ! run_tool_with_log "$probe_log" \
                "$VENV_PY" "$SCRIPT_DIR/web_service_discovery.py" probe \
                --target "$domain" \
                --ports "$ports_file" \
                --output "$probed_file" \
                --timeout "$WEB_SERVICE_PROBE_TIMEOUT" \
                --workers "$WEB_SERVICE_PROBE_WORKERS"; then
            print_warning "HTTP(S) probing failed for some or all open ports; keeping default crawl endpoints"
        fi
    fi

    while IFS= read -r endpoint; do
        [ -n "$endpoint" ] && append_unique_line "$endpoints_file" "$endpoint"
    done < "$probed_file"

    endpoint_count="$(count_lines_file "$endpoints_file")"
    print_status "Directory crawler will inspect $endpoint_count HTTP(S) endpoint(s) for $domain"
}

# Function to run the web email checker against every discovered endpoint and
# merge each endpoint's strict email-only output into the normal Web source.
run_web_checker() {
    local target="$1"
    local phase="${2:-original}"
    local endpoints_file="$TARGET_WORK_DIR/web_crawl_endpoints.txt"
    local endpoint_dir="$TARGET_WORK_DIR/web_endpoints"
    local endpoint_count=0
    local runner_exit=0
    local progress_start progress_end
    local -a runner_args=()

    if [[ ! "$WEB_ENDPOINT_WORKERS" =~ ^[1-9][0-9]*$ ]]; then
        print_error "--endpoint-workers / EMAILGRAB_ENDPOINT_WORKERS must be a positive integer"
        return 2
    fi

    print_header "🔍 Running Web Email Checker..."
    mkdir -p "$endpoint_dir"
    rm -f -- "$WEB_EMAILS_FILE"
    WEB_EMAILS_COUNT=0

    discover_web_crawl_endpoints "$target" "$endpoints_file" || true
    endpoint_count="$(count_lines_file "$endpoints_file")"
    # Discovery earns 10% of this collector's share; crawling earns 85% and
    # merging the endpoint outputs earns the remaining 5%.
    progress_start="$(progress_calculate_units "$phase" 1000)"
    progress_end="$(progress_calculate_units "$phase" 9500)"
    progress_emit "$(progress_from_units "$progress_start")"

    if [ "$VERBOSE" = true ]; then
        print_status "Max depth: $MAX_DEPTH, Max pages per endpoint: $MAX_PAGES"
        print_status "Threads: $THREADS, Delay: $DELAY"
        print_status "Concurrent endpoint crawlers: $WEB_ENDPOINT_WORKERS"
    fi

    runner_args=(
        --endpoints "$endpoints_file" --output-dir "$endpoint_dir"
        --output-emails "$WEB_EMAILS_FILE" --python "$VENV_PY"
        --workers "$WEB_ENDPOINT_WORKERS" --timeout "$TOOL_TIMEOUT"
        --kill-grace "$TOOL_KILL_GRACE" --max-depth "$MAX_DEPTH"
        --max-pages "$MAX_PAGES" --threads "$THREADS" --delay "$DELAY"
        --target "$target" --progress-file "$EMAILGRAB_PROGRESS_FILE"
        --progress-start "$progress_start" --progress-end "$progress_end"
    )
    [ "$TOR_ENABLED" = true ] && runner_args+=(--tor)
    progress_render_enabled || runner_args+=(--no-progress-bar)
    # The scheduler applies the timeout and Tor routing to each attempt. A
    # timeout around the whole pool would truncate a large endpoint list.
    PATH="$VENV_BIN:$PATH" "$VENV_PY" "$SCRIPT_DIR/web_endpoint_runner.py" \
        "${runner_args[@]}" &
    WEB_ENDPOINT_PID=$!
    wait "$WEB_ENDPOINT_PID"
    runner_exit=$?
    WEB_ENDPOINT_PID=""
    if [ "$runner_exit" -ne 0 ]; then
        print_error "Web endpoint runner failed (exit code $runner_exit); results are incomplete"
        return "$runner_exit"
    fi
    progress_emit "$(progress_calculate "$phase" 10000)"

    WEB_EMAILS_COUNT="$(count_email_file "$WEB_EMAILS_FILE")"
    if [ "$WEB_EMAILS_COUNT" -gt 0 ]; then
        print_success "Web checker found $WEB_EMAILS_COUNT emails across $endpoint_count endpoint(s)"
    else
        print_warning "Web checker found no emails across $endpoint_count endpoint(s)"
    fi
}

# Function to run whois email checker
run_whois_checker() {
    local target="$1"
    local domain
    domain=$(extract_domain "$target")
    
    print_header "🔍 Running Whois Email Checker..."
    
    if [ "$VERBOSE" = true ]; then
        print_status "Querying whois for: $domain"
    fi
    
    local log_file="$TARGET_WORK_DIR/whois_checker.log"
    local retry_log="$TARGET_WORK_DIR/whois_checker_retry.log"
    local attempt
    local exit_code=0

    WHOIS_EMAILS_COUNT=0

    for attempt in 1 2; do
        local current_log="$log_file"
        if [ "$attempt" -eq 2 ]; then
            current_log="$retry_log"
        fi

        rm -f "$WHOIS_EMAILS_FILE"
        run_tool_with_log "$current_log" \
            "$VENV_PY" "$SCRIPT_DIR/whois_email_checker.py" "$domain" \
            --output "$WHOIS_EMAILS_FILE" \
            --format txt
        exit_code=$?

        WHOIS_EMAILS_COUNT=$(count_email_file "$WHOIS_EMAILS_FILE")

        if [ "$exit_code" -eq 0 ]; then
            if [ "$WHOIS_EMAILS_COUNT" -gt 0 ]; then
                print_success "Whois checker found $WHOIS_EMAILS_COUNT emails"
            else
                print_warning "Whois checker found no emails"
            fi
            return
        fi

        if [ "$attempt" -eq 1 ]; then
            print_warning "Whois checker failed (exit code $exit_code); retrying once..."
        fi
    done

    print_warning "Whois checker failed (exit code $exit_code)"
    if [ "$VERBOSE" = true ] && [ "$SILENT" != true ]; then
        print_status "Log: $retry_log"
        tail -n 20 "$retry_log"
    fi
}

# Function to run search email checker
run_search_checker() {
    local target="$1"
    local domain
    domain=$(extract_domain "$target")
    
    print_header "🔍 Running Search Engine Email Checker..."
    
    if [ "$VERBOSE" = true ]; then
        print_status "Searching engines: $SEARCH_ENGINES for: $domain"
    fi
    
    local log_file="$TARGET_WORK_DIR/search_checker.log"
    local retry_log="$TARGET_WORK_DIR/search_checker_retry.log"
    local attempt
    local exit_code=0

    SEARCH_EMAILS_COUNT=0

    for attempt in 1 2; do
        local current_log="$log_file"
        if [ "$attempt" -eq 2 ]; then
            current_log="$retry_log"
        fi

        rm -f "$SEARCH_EMAILS_FILE"
        local cmd=( "$VENV_PY" "$SCRIPT_DIR/search_email_checker.py" "$domain" \
            --engines "$SEARCH_ENGINES" \
            --delay "$DELAY" \
            --output "$SEARCH_EMAILS_FILE" \
            --format txt )
        if [ "$SEARCH_INSECURE" = true ]; then
            cmd+=(--insecure)
        fi

        run_tool_with_log "$current_log" "${cmd[@]}"
        exit_code=$?

        SEARCH_EMAILS_COUNT=$(count_email_file "$SEARCH_EMAILS_FILE")

        if [ "$exit_code" -eq 0 ]; then
            if [ "$SEARCH_EMAILS_COUNT" -gt 0 ]; then
                print_success "Search checker found $SEARCH_EMAILS_COUNT emails"
            else
                print_warning "Search checker found no emails"
            fi
            return
        fi

        if [ "$attempt" -eq 1 ]; then
            print_warning "Search checker failed (exit code $exit_code); retrying once..."
        fi
    done

    print_warning "Search checker failed (exit code $exit_code)"
    if [ "$VERBOSE" = true ] && [ "$SILENT" != true ]; then
        print_status "Log: $retry_log"
        tail -n 20 "$retry_log"
    fi
}

# Function to run GPG email checker
run_gpg_checker() {
    local target="$1"
    local domain
    domain=$(extract_domain "$target")
    
    print_header "🔍 Running GPG/PGP Email Checker..."
    
    if [ "$VERBOSE" = true ]; then
        print_status "Searching GPG key servers for: $domain"
    fi

    local log_file="$TARGET_WORK_DIR/gpg_checker.log"
    local retry_log="$TARGET_WORK_DIR/gpg_checker_retry.log"
    local gpg_emails_file="$TARGET_WORK_DIR/gpg_emails.txt"
    local cmd=( "$VENV_PY" "$SCRIPT_DIR/gpg_email_checker.py" "$domain" --output "$gpg_emails_file" )
    local attempt
    local exit_code=0
    local count=0

    if [ "$SILENT" != true ]; then
        cmd+=(--verbose)
    fi

    for attempt in 1 2; do
        rm -f "$gpg_emails_file"
        if [ "$SILENT" = true ]; then
            if [ "$attempt" -eq 1 ]; then
                run_tool_with_log "$log_file" "${cmd[@]}"
            else
                run_tool_with_log "$retry_log" "${cmd[@]}"
            fi
            exit_code=$?
        else
            run_tool_streaming "${cmd[@]}"
            exit_code=$?
        fi

        if [ -f "$gpg_emails_file" ] && [ -s "$gpg_emails_file" ]; then
            count=$(count_email_file "$gpg_emails_file")
        else
            count=0
        fi

        if [ "$exit_code" -eq 0 ]; then
            GPG_EMAILS_COUNT="$count"
            if [ "$count" -gt 0 ]; then
                print_success "GPG email checker found $count emails"
            else
                print_warning "GPG email checker found no emails"
            fi
            return
        fi

        if [ "$attempt" -eq 1 ]; then
            print_warning "GPG email checker failed (exit code $exit_code); retrying once..."
        fi
    done

    GPG_EMAILS_COUNT=0
    print_warning "GPG email checker failed (exit code $exit_code)"
}

run_webfinder_checker() {
    local target="$1"
    local domain
    domain=$(extract_domain "$target")

    print_header "🔍 Running Web Email Finder..."

    if [ "$VERBOSE" = true ]; then
        print_status "Scraping common pages for: $domain"
    fi

    local log_file="$TARGET_WORK_DIR/webfinder_checker.log"
    local retry_log="$TARGET_WORK_DIR/webfinder_checker_retry.log"
    local cmd=( "$VENV_PY" "$SCRIPT_DIR/web_email_finder.py" "$domain" --output "$WEBFINDER_EMAILS_FILE" --max-pages "$MAX_PAGES" )
    local attempt
    local exit_code=0
    local count=0

    if [ "$SILENT" != true ]; then
        cmd+=(--verbose)
    fi

    WEBFINDER_EMAILS_COUNT=0

    for attempt in 1 2; do
        rm -f "$WEBFINDER_EMAILS_FILE"
        if [ "$SILENT" = true ]; then
            if [ "$attempt" -eq 1 ]; then
                run_tool_with_log "$log_file" "${cmd[@]}"
            else
                run_tool_with_log "$retry_log" "${cmd[@]}"
            fi
            exit_code=$?
        else
            run_tool_streaming "${cmd[@]}"
            exit_code=$?
        fi

        count=$(count_email_file "$WEBFINDER_EMAILS_FILE")

        if [ "$exit_code" -eq 0 ]; then
            WEBFINDER_EMAILS_COUNT="$count"
            if [ "$count" -gt 0 ]; then
                print_success "Web Email Finder found $count emails"
            else
                print_warning "Web Email Finder found no emails"
            fi
            return
        fi

        if [ "$attempt" -eq 1 ]; then
            print_warning "Web Email Finder failed (exit code $exit_code); retrying once..."
        fi
    done

    WEBFINDER_EMAILS_COUNT=0
    print_warning "Web Email Finder failed (exit code $exit_code)"
}

run_github_checker() {
    local target="$1"
    local domain
    domain=$(extract_domain "$target")

    print_header "🔍 Running GitHub Email Checker..."

    if [ "$VERBOSE" = true ]; then
        print_status "Searching public GitHub code for: $domain"
        if [ -n "${GITHUB_TOKEN:-}" ]; then
            print_status "Using GITHUB_TOKEN for GitHub API code search"
        else
            print_status "GITHUB_TOKEN not set; using public GitHub web search fallback"
        fi
    fi

    local log_file="$TARGET_WORK_DIR/github_checker.log"
    local retry_log="$TARGET_WORK_DIR/github_checker_retry.log"
    local cmd=( "$VENV_PY" "$SCRIPT_DIR/github_email_checker.py" "$domain" --output "$GITHUB_EMAILS_FILE" --format txt )
    local attempt
    local exit_code=0
    local count=0

    if [ "$SILENT" != true ]; then
        cmd+=(--verbose)
    fi

    GITHUB_EMAILS_COUNT=0

    for attempt in 1 2; do
        rm -f "$GITHUB_EMAILS_FILE"
        if [ "$SILENT" = true ]; then
            if [ "$attempt" -eq 1 ]; then
                run_tool_with_log "$log_file" "${cmd[@]}"
            else
                run_tool_with_log "$retry_log" "${cmd[@]}"
            fi
            exit_code=$?
        else
            run_tool_streaming "${cmd[@]}"
            exit_code=$?
        fi

        count=$(count_email_file "$GITHUB_EMAILS_FILE")

        if [ "$exit_code" -eq 0 ]; then
            GITHUB_EMAILS_COUNT="$count"
            if [ "$count" -gt 0 ]; then
                print_success "GitHub checker found $count emails"
            else
                print_warning "GitHub checker found no emails"
            fi
            return
        fi

        if [ "$attempt" -eq 1 ]; then
            print_warning "GitHub checker failed (exit code $exit_code); retrying once..."
        fi
    done

    GITHUB_EMAILS_COUNT=0
    print_warning "GitHub checker failed (exit code $exit_code)"
}

# Function to run the passive extra-sources checker (crt.sh, security.txt,
# SOA RNAME, RDAP, and optional Hunter.io when HUNTER_API_KEY is set).
run_extra_checker() {
    local target="$1"
    local domain
    domain=$(extract_domain "$target")

    print_header "🔍 Running Passive Extra Sources (crt.sh, security.txt, SOA, RDAP)..."

    if [ "$VERBOSE" = true ]; then
        print_status "Collecting passive sources for: $domain"
    fi

    local log_file="$TARGET_WORK_DIR/extra_sources.log"
    local retry_log="$TARGET_WORK_DIR/extra_sources_retry.log"
    local cmd=( "$VENV_PY" "$SCRIPT_DIR/extra_sources.py" "$domain" --output "$EXTRA_EMAILS_FILE" )
    local attempt
    local exit_code=0
    local count=0

    if [ "$SEARCH_INSECURE" = true ]; then
        cmd+=(--insecure)
    fi
    if [ "$SILENT" != true ]; then
        cmd+=(--verbose)
    fi

    EXTRA_EMAILS_COUNT=0

    for attempt in 1 2; do
        rm -f "$EXTRA_EMAILS_FILE"
        if [ "$SILENT" = true ]; then
            if [ "$attempt" -eq 1 ]; then
                run_tool_with_log "$log_file" "${cmd[@]}"
            else
                run_tool_with_log "$retry_log" "${cmd[@]}"
            fi
            exit_code=$?
        else
            run_tool_streaming "${cmd[@]}"
            exit_code=$?
        fi

        count=$(count_email_file "$EXTRA_EMAILS_FILE")

        if [ "$exit_code" -eq 0 ]; then
            EXTRA_EMAILS_COUNT="$count"
            if [ "$count" -gt 0 ]; then
                print_success "Extra sources found $count emails"
            else
                print_warning "Extra sources found no emails"
            fi
            return
        fi

        if [ "$attempt" -eq 1 ]; then
            print_warning "Extra sources failed (exit code $exit_code); retrying once..."
        fi
    done

    EXTRA_EMAILS_COUNT=0
    print_warning "Extra sources failed (exit code $exit_code)"
}

# Function to run EmailHarvester email checker
run_emailharvester_checker() {
    local target="$1"
    local domain
    domain=$(extract_domain "$target")
    
    print_header "🔍 Running EmailHarvester Email Checker..."
    
    if [ "$VERBOSE" = true ]; then
        print_status "Using EmailHarvester for: $domain"
    fi

    local log_file="$TARGET_WORK_DIR/emailharvester_checker.log"
    local retry_log="$TARGET_WORK_DIR/emailharvester_checker_retry.log"
    local emailharvester_emails_file="$TARGET_WORK_DIR/emailharvester_emails.txt"
    local cmd=( "$VENV_PY" "$SCRIPT_DIR/emailharvester_checker.py" "$domain" --output "$emailharvester_emails_file" )
    local attempt
    local exit_code=0
    local count=0

    if [ "$SILENT" != true ]; then
        cmd+=(--verbose)
    fi

    for attempt in 1 2; do
        rm -f "$emailharvester_emails_file"
        if [ "$SILENT" = true ]; then
            if [ "$attempt" -eq 1 ]; then
                run_tool_with_log "$log_file" "${cmd[@]}"
            else
                run_tool_with_log "$retry_log" "${cmd[@]}"
            fi
            exit_code=$?
        else
            run_tool_streaming "${cmd[@]}"
            exit_code=$?
        fi

        if [ -f "$emailharvester_emails_file" ] && [ -s "$emailharvester_emails_file" ]; then
            count=$(count_email_file "$emailharvester_emails_file")
        else
            count=0
        fi

        if [ "$exit_code" -eq 0 ]; then
            EMAILHARVESTER_EMAILS_COUNT="$count"
            if [ "$count" -gt 0 ]; then
                print_success "EmailHarvester checker found $count emails"
            else
                print_warning "EmailHarvester checker found no emails"
            fi
            return
        fi

        if [ "$attempt" -eq 1 ]; then
            print_warning "EmailHarvester checker failed (exit code $exit_code); retrying once..."
        fi
    done

    EMAILHARVESTER_EMAILS_COUNT=0
    print_warning "EmailHarvester checker failed (exit code $exit_code)"
}

# Function to run TheHarvester email checker
run_theharvester_checker() {
    local target="$1"
    local domain
    domain=$(extract_domain "$target")
    
    print_header "🔍 Running TheHarvester Email Checker..."
    
    if [ "$VERBOSE" = true ]; then
        print_status "Using TheHarvester for: $domain"
    fi

    local log_file="$TARGET_WORK_DIR/theharvester_checker.log"
    local retry_log="$TARGET_WORK_DIR/theharvester_checker_retry.log"
    local theharvester_emails_file="$TARGET_WORK_DIR/theharvester_emails.txt"
    local cmd=( "$VENV_PY" "$SCRIPT_DIR/theharvester_checker.py" "$domain" --output "$theharvester_emails_file" )
    local attempt
    local exit_code=0
    local count=0

    if [ "$SILENT" != true ]; then
        cmd+=(--verbose)
    fi

    for attempt in 1 2; do
        rm -f "$theharvester_emails_file"
        if [ "$SILENT" = true ]; then
            if [ "$attempt" -eq 1 ]; then
                run_tool_with_log "$log_file" "${cmd[@]}"
            else
                run_tool_with_log "$retry_log" "${cmd[@]}"
            fi
            exit_code=$?
        else
            run_tool_streaming "${cmd[@]}"
            exit_code=$?
        fi

        if [ -f "$theharvester_emails_file" ] && [ -s "$theharvester_emails_file" ]; then
            count=$(count_email_file "$theharvester_emails_file")
        else
            count=0
        fi

        if [ "$exit_code" -eq 0 ]; then
            THEHARVESTER_EMAILS_COUNT="$count"
            if [ "$count" -gt 0 ]; then
                print_success "TheHarvester checker found $count emails"
            else
                print_warning "TheHarvester checker found no emails"
            fi
            return
        fi

        if [ "$attempt" -eq 1 ]; then
            print_warning "TheHarvester checker failed (exit code $exit_code); retrying once..."
        fi
    done

    THEHARVESTER_EMAILS_COUNT=0
    print_warning "TheHarvester checker failed (exit code $exit_code)"
}

run_target_workflow() {
    local target="$1"
    local index="$2"
    local target_total=0
    local target_unique=0
    local full_tool_target=true
    local progress_phase=original

    reset_target_stats
    prepare_target_workspace "$target" "$index"
    if ! is_original_scan_target "$target"; then
        full_tool_target=false
        progress_phase=expanded
    fi

    if [ "$TARGET_COUNT" -gt 1 ]; then
        print_status "Starting email discovery for target $index/$TARGET_COUNT: $target"
    else
        print_status "Starting comprehensive email discovery for: $target"
    fi
    if [ "$full_tool_target" != true ]; then
        if [ "$FULL_MODE" = true ]; then
            print_status "Discovered subdomain full scope: $(selected_subdomain_tools_display)"
        else
            print_status "Discovered subdomain scope: $(selected_subdomain_tools_display)"
        fi
    fi

    if [ "$RUN_MAIL" = true ] && should_run_tool_for_target "$target" mail; then
        run_mailserver_recon "$target"
        progress_update "$progress_phase"
        maybe_blank_line
    fi
    if [ "$RUN_WEB" = true ] && should_run_tool_for_target "$target" web; then
        run_web_checker "$target" "$progress_phase" || return $?
        progress_update "$progress_phase"
        maybe_blank_line
    fi
    if [ "$RUN_WHOIS" = true ] && should_run_tool_for_target "$target" whois; then
        run_whois_checker "$target"
        progress_update "$progress_phase"
        maybe_blank_line
    fi
    if [ "$RUN_SEARCH" = true ] && should_run_tool_for_target "$target" search; then
        run_search_checker "$target"
        progress_update "$progress_phase"
        maybe_blank_line
    fi
    if [ "$RUN_GPG" = true ] && should_run_tool_for_target "$target" gpg; then
        run_gpg_checker "$target"
        progress_update "$progress_phase"
        maybe_blank_line
    fi
    if [ "$RUN_WEBFINDER" = true ] && should_run_tool_for_target "$target" webfinder; then
        run_webfinder_checker "$target"
        progress_update "$progress_phase"
        maybe_blank_line
    fi
    if [ "$RUN_GITHUB" = true ] && should_run_tool_for_target "$target" github; then
        run_github_checker "$target"
        progress_update "$progress_phase"
        maybe_blank_line
    fi
    if [ "$RUN_EXTRA" = true ] && should_run_tool_for_target "$target" extra; then
        run_extra_checker "$target"
        progress_update "$progress_phase"
        maybe_blank_line
    fi
    if [ "$RUN_EMAILHARVESTER" = true ] && should_run_tool_for_target "$target" emailharvester; then
        run_emailharvester_checker "$target"
        progress_update "$progress_phase"
        maybe_blank_line
    fi
    if [ "$RUN_THEHARVESTER" = true ] && should_run_tool_for_target "$target" theharvester; then
        run_theharvester_checker "$target"
        progress_update "$progress_phase"
        maybe_blank_line
    fi

    merge_current_target_emails
    if ! accumulate_target_emails "$target"; then
        print_error "Failed to collect automatic email-list results for $target"
        return 1
    fi
    target_total="$TOTAL_EMAILS_COUNT"
    target_unique="$UNIQUE_EMAILS_COUNT"
    append_target_summary "$target" "$target_total" "$target_unique"
    append_mailserver_recon_for_target "$target"
    add_current_counts_to_aggregate "$target"
    add_current_target_final_sources "$target"
}

# Function to merge and deduplicate emails
merge_emails() {
    print_header "🔄 Merging and deduplicating emails..."

    "$VENV_PY" "$SCRIPT_DIR/email_result_merger.py" merge \
        "${FINAL_SOURCE_ARGS[@]}" \
        --output-emails "$MERGED_EMAILS_FILE" \
        --output-sources "$EMAIL_SOURCE_MAP_FILE" \
        --summary "$MERGE_SUMMARY_FILE"

    # shellcheck disable=SC1090
    . "$MERGE_SUMMARY_FILE"

    if [ "$UNIQUE_EMAILS_COUNT" -gt 0 ]; then
        print_success "Merged $TOTAL_EMAILS_COUNT source emails into $UNIQUE_EMAILS_COUNT unique emails"
    else
        print_warning "No emails found to merge"
    fi
}

print_target_summaries() {
    local color_header="${1:-true}"
    if [ "$TARGET_COUNT" -le 1 ] || [ ! -f "$TARGET_SUMMARY_FILE" ]; then
        return
    fi

    echo ""
    if [ "$color_header" = true ]; then
        print_result_header "📌 TARGET SUMMARIES:"
    else
        echo "Target Summaries:"
    fi
    echo "----------------------------------------"
    printf "%-28s %5s %5s %6s %5s %9s %6s %6s %14s %13s %6s %6s %5s\n" \
        "Target" "Web" "Whois" "Search" "GPG" "WebFind" "GitHub" "Extra" "EmailHarvest" "TheHarvest" "Total" "Unique" "MX"

    local row_target row_web row_whois row_search row_gpg row_webfinder row_github row_extra
    local row_emailharvester row_theharvester row_total row_unique row_mail_hosts row_mail_count
    while IFS=$'\t' read -r row_target row_web row_whois row_search row_gpg row_webfinder row_github \
        row_extra row_emailharvester row_theharvester row_total row_unique row_mail_hosts; do
        row_mail_count=0
        if [ -n "$row_mail_hosts" ]; then
            row_mail_count=$(awk -F';' '{print NF}' <<< "$row_mail_hosts")
        fi
        printf "%-28s %5s %5s %6s %5s %9s %6s %6s %14s %13s %6s %6s %5s\n" \
            "$row_target" "$row_web" "$row_whois" "$row_search" "$row_gpg" \
            "$row_webfinder" "$row_github" "$row_extra" "$row_emailharvester" "$row_theharvester" \
            "$row_total" "$row_unique" "$row_mail_count"
    done < "$TARGET_SUMMARY_FILE"
}

print_target_summaries_compact() {
    local color_header="${1:-true}"
    if [ "$TARGET_COUNT" -le 1 ] || [ ! -f "$TARGET_SUMMARY_FILE" ]; then
        return
    fi

    echo ""
    if [ "$color_header" = true ]; then
        print_result_header "TARGET SUMMARY"
    else
        echo "Target Summary:"
    fi
    printf "%-34s %7s %7s %5s\n" "Target" "Unique" "Hits" "MX"

    local row_target row_web row_whois row_search row_gpg row_webfinder row_github row_extra
    local row_emailharvester row_theharvester row_total row_unique row_mail_hosts row_mail_count
    while IFS=$'\t' read -r row_target row_web row_whois row_search row_gpg row_webfinder row_github \
        row_extra row_emailharvester row_theharvester row_total row_unique row_mail_hosts; do
        row_mail_count=0
        if [ -n "$row_mail_hosts" ]; then
            row_mail_count=$(awk -F';' '{print NF}' <<< "$row_mail_hosts")
        fi
        printf "%-34s %7s %7s %5s\n" \
            "$row_target" "$row_unique" "$row_total" "$row_mail_count"
    done < "$TARGET_SUMMARY_FILE"
}

email_source_counts_display() {
    local parts=()

    [ "$WEB_EMAILS_COUNT" -gt 0 ] && parts+=("Web=$WEB_EMAILS_COUNT")
    [ "$WHOIS_EMAILS_COUNT" -gt 0 ] && parts+=("Whois=$WHOIS_EMAILS_COUNT")
    [ "$SEARCH_EMAILS_COUNT" -gt 0 ] && parts+=("Search=$SEARCH_EMAILS_COUNT")
    [ "$GPG_EMAILS_COUNT" -gt 0 ] && parts+=("GPG=$GPG_EMAILS_COUNT")
    [ "$WEBFINDER_EMAILS_COUNT" -gt 0 ] && parts+=("WebFinder=$WEBFINDER_EMAILS_COUNT")
    [ "$GITHUB_EMAILS_COUNT" -gt 0 ] && parts+=("GitHub=$GITHUB_EMAILS_COUNT")
    [ "$EMAILHARVESTER_EMAILS_COUNT" -gt 0 ] && parts+=("EmailHarvester=$EMAILHARVESTER_EMAILS_COUNT")
    [ "$THEHARVESTER_EMAILS_COUNT" -gt 0 ] && parts+=("TheHarvester=$THEHARVESTER_EMAILS_COUNT")

    if [ "${#parts[@]}" -eq 0 ]; then
        printf 'none'
    else
        join_values ", " "${parts[@]}"
    fi
}

print_emails_section() {
    local color_header="${1:-true}"
    local numbered="${2:-true}"

    echo ""
    if [ "$UNIQUE_EMAILS_COUNT" -gt 0 ]; then
        if [ "$color_header" = true ]; then
            print_result_header "EMAIL ADDRESSES FOUND ($UNIQUE_EMAILS_COUNT)"
        else
            echo "Email Addresses Found ($UNIQUE_EMAILS_COUNT):"
        fi
        echo "----------------------------------------"

        if [ -f "$MERGED_EMAILS_FILE" ]; then
            local counter=1
            local email
            while IFS= read -r email; do
                if [ "$numbered" = true ]; then
                    printf "%3d. %s\n" "$counter" "$email"
                else
                    printf "%s\n" "$email"
                fi
                counter=$((counter + 1))
            done < "$MERGED_EMAILS_FILE"
        fi
    else
        echo "No email addresses found"
    fi
}

print_compact_run_summary() {
    local color_header="${1:-true}"
    local duration="$2"

    echo ""
    if [ "$color_header" = true ]; then
        print_result_header "RUN SUMMARY"
    else
        echo "Run Summary:"
    fi

    if [ "$ORIGINAL_TARGET_COUNT" -gt 1 ]; then
        echo "Original Targets: $ORIGINAL_TARGETS_DISPLAY"
    fi
    if [ "$TARGET_COUNT" -gt 1 ]; then
        echo "Email Scan Targets: $TARGET_COUNT"
    else
        echo "Target: $TARGETS_DISPLAY"
    fi
    echo "Emails: $UNIQUE_EMAILS_COUNT unique, $TOTAL_EMAILS_COUNT source hits"
    if [ "${#AUTOMATIC_EMAIL_LIST_FILES[@]}" -eq 1 ]; then
        echo "Email List File: ${AUTOMATIC_EMAIL_LIST_FILES[0]}"
    elif [ "${#AUTOMATIC_EMAIL_LIST_FILES[@]}" -gt 1 ]; then
        echo "Email List Files: $(join_values ", " "${AUTOMATIC_EMAIL_LIST_FILES[@]}")"
    fi
    echo "Email Source Hits: $(email_source_counts_display)"
    echo "Tools Run: $(selected_tools_display)"
    if [ "$RUN_SUBDOMAINS" = true ]; then
        echo "Subdomain Email Tools: $(selected_subdomain_tools_display)"
    fi
    echo "Subdomains Found: $SUBDOMAIN_COUNT via ${SUBDOMAIN_TOOL_NAME:-unavailable}"
    echo "Mail Servers Found: $MAILSERVER_COUNT"
    echo "Duration: ${duration}s"
}

print_discovered_subdomains() {
    if [ "$SUBDOMAIN_COUNT" -le 0 ] || [ ! -f "$DISCOVERED_SUBDOMAINS_FILE" ]; then
        return
    fi

    echo ""
    print_result_header "🌐 DISCOVERED SUBDOMAINS ($SUBDOMAIN_COUNT):"
    echo "----------------------------------------"
    local counter=1
    local subdomain
    while IFS= read -r subdomain; do
        printf "%3d. %s\n" "$counter" "$subdomain"
        counter=$((counter + 1))
    done < "$DISCOVERED_SUBDOMAINS_FILE"
}

print_discovered_subdomains_plain() {
    if [ "$SUBDOMAIN_COUNT" -le 0 ] || [ ! -f "$DISCOVERED_SUBDOMAINS_FILE" ]; then
        return
    fi

    echo ""
    echo "Discovered Subdomains ($SUBDOMAIN_COUNT):"
    echo "----------------------------------------"
    local counter=1
    local subdomain
    while IFS= read -r subdomain; do
        printf "%3d. %s\n" "$counter" "$subdomain"
        counter=$((counter + 1))
    done < "$DISCOVERED_SUBDOMAINS_FILE"
}

write_targets_json_array() {
    echo "  \"targets\": ["
    local first=true
    local target
    for target in "${TARGETS[@]}"; do
        if [ "$first" = true ]; then
            first=false
        else
            echo ","
        fi
        echo -n "    $(json_quote "$target")"
    done
    echo ""
    echo "  ],"
}

write_original_targets_json_array() {
    echo "  \"original_targets\": ["
    local first=true
    local target
    for target in "${ORIGINAL_TARGETS[@]}"; do
        if [ "$first" = true ]; then
            first=false
        else
            echo ","
        fi
        echo -n "    $(json_quote "$target")"
    done
    echo ""
    echo "  ],"
}

write_discovered_subdomains_json_array() {
    echo "  \"discovered_subdomains\": ["
    if [ -f "$DISCOVERED_SUBDOMAINS_FILE" ]; then
        local first=true
        local subdomain
        while IFS= read -r subdomain; do
            [ -z "$subdomain" ] && continue
            if [ "$first" = true ]; then
                first=false
            else
                echo ","
            fi
            echo -n "    $(json_quote "$subdomain")"
        done < "$DISCOVERED_SUBDOMAINS_FILE"
        if [ "$first" = false ]; then
            echo ""
        fi
    fi
    echo "  ],"
}

write_emails_json_array() {
    echo "  \"emails\": ["
    if [ -f "$MERGED_EMAILS_FILE" ]; then
        local first=true
        local email
        while IFS= read -r email; do
            if [ "$first" = true ]; then
                first=false
            else
                echo ","
            fi
            echo -n "    $(json_quote "$email")"
        done < "$MERGED_EMAILS_FILE"
        if [ "$first" = false ]; then
            echo ""
        fi
    fi
    echo "  ],"
}

write_mail_servers_json_array() {
    echo "  \"mail_servers\": ["
    if [ "${#MAILSERVER_HOSTS[@]}" -gt 0 ]; then
        local first=true
        local mhost
        for mhost in "${MAILSERVER_HOSTS[@]}"; do
            if [ "$first" = true ]; then
                first=false
            else
                echo ","
            fi
            echo -n "    $(json_quote "$mhost")"
        done
        echo ""
    fi
    echo "  ],"
}

write_target_summaries_json_array() {
    echo "  \"target_summaries\": ["
    if [ -f "$TARGET_SUMMARY_FILE" ]; then
        local first_summary=true
        local row_target row_web row_whois row_search row_gpg row_webfinder row_github row_extra
        local row_emailharvester row_theharvester row_total row_unique row_mail_hosts
        while IFS=$'\t' read -r row_target row_web row_whois row_search row_gpg row_webfinder row_github \
            row_extra row_emailharvester row_theharvester row_total row_unique row_mail_hosts; do
            if [ "$first_summary" = true ]; then
                first_summary=false
            else
                echo ","
            fi
            echo "    {"
            echo "      \"target\": $(json_quote "$row_target"),"
            echo "      \"web_emails_found\": $row_web,"
            echo "      \"whois_emails_found\": $row_whois,"
            echo "      \"search_emails_found\": $row_search,"
            echo "      \"gpg_emails_found\": $row_gpg,"
            echo "      \"webfinder_emails_found\": $row_webfinder,"
            echo "      \"github_emails_found\": $row_github,"
            echo "      \"extra_emails_found\": $row_extra,"
            echo "      \"emailharvester_emails_found\": $row_emailharvester,"
            echo "      \"theharvester_emails_found\": $row_theharvester,"
            echo "      \"total_emails\": $row_total,"
            echo "      \"unique_emails\": $row_unique,"
            echo "      \"mail_servers\": ["
            if [ -n "$row_mail_hosts" ]; then
                local first_host=true
                local host
                IFS=';' read -ra summary_hosts <<< "$row_mail_hosts"
                for host in "${summary_hosts[@]}"; do
                    if [ "$first_host" = true ]; then
                        first_host=false
                    else
                        echo ","
                    fi
                    echo -n "        $(json_quote "$host")"
                done
                echo ""
            fi
            echo "      ]"
            echo -n "    }"
        done < "$TARGET_SUMMARY_FILE"
        if [ "$first_summary" = false ]; then
            echo ""
        fi
    fi
    echo "  ],"
}

# Function to generate output
generate_output() {
    local end_time
    end_time=$(date +%s)
    local duration=$((end_time - START_TIME))
    local recon_file="$MAILSERVER_RECON_FILE"
    if [ "$TARGET_COUNT" -gt 1 ]; then
        recon_file="$ALL_MAILSERVER_RECON_FILE"
    fi
    
    print_result_header "EMAILGRAB RESULTS"
    echo "============================================================"
    print_emails_section true true
    print_compact_run_summary true "$duration"

    if [ "$VERBOSE" = true ] || [ "$DEBUG" = true ]; then
        print_target_summaries_compact true
        print_target_summaries
        print_discovered_subdomains

        echo ""
        print_result_header "MAIL SERVER RECON"
        echo "----------------------------------------"
        if [ -f "$recon_file" ] && [ -s "$recon_file" ]; then
            cat "$recon_file"
        else
            echo "No mail server information available"
        fi
    fi
    
    # Export to file if requested
    if [ -n "$OUTPUT_FILE" ]; then
        export_to_file "$OUTPUT_FILE" "$OUTPUT_FORMAT"
    fi
}

# Function to export results to file
export_to_file() {
    local file="$1"
    local format="$2"
    local recon_file="$MAILSERVER_RECON_FILE"
    if [ "$TARGET_COUNT" -gt 1 ]; then
        recon_file="$ALL_MAILSERVER_RECON_FILE"
    fi
    
    print_status "Exporting results to $file (format: $format)"
    
    case "$format" in
        "txt")
            {
                echo "EmailGrab Results"
                echo "================="
                print_emails_section false false
                print_compact_run_summary false "$duration"

                if [ "$VERBOSE" = true ] || [ "$DEBUG" = true ]; then
                    print_target_summaries_compact false
                    print_target_summaries false
                    print_discovered_subdomains_plain
                    echo ""
                    echo "Mail Server Recon:"
                    echo "------------------"
                    if [ -f "$recon_file" ] && [ -s "$recon_file" ]; then
                        cat "$recon_file"
                    else
                        echo "No mail server information available"
                    fi
                fi
            } > "$file"
            ;;
        "csv")
            "$VENV_PY" "$SCRIPT_DIR/email_result_merger.py" export-csv \
                --sources-json "$EMAIL_SOURCE_MAP_FILE" \
                --target "$TARGETS_DISPLAY" > "$file"
            ;;
        "json")
            {
                echo "{"
                echo "  \"target\": $(json_quote "$TARGETS_DISPLAY"),"
                write_original_targets_json_array
                write_targets_json_array
                echo "  \"targets_run\": $TARGET_COUNT,"
                write_emails_json_array
                echo "  \"subdomain_tool\": $(json_quote "${SUBDOMAIN_TOOL_NAME:-unavailable}"),"
                echo "  \"subdomains_found\": $SUBDOMAIN_COUNT,"
                write_discovered_subdomains_json_array
                echo "  \"web_emails_found\": $WEB_EMAILS_COUNT,"
                echo "  \"whois_emails_found\": $WHOIS_EMAILS_COUNT,"
                echo "  \"search_emails_found\": $SEARCH_EMAILS_COUNT,"
                echo "  \"gpg_emails_found\": $GPG_EMAILS_COUNT,"
                echo "  \"webfinder_emails_found\": $WEBFINDER_EMAILS_COUNT,"
                echo "  \"github_emails_found\": $GITHUB_EMAILS_COUNT,"
                echo "  \"emailharvester_emails_found\": $EMAILHARVESTER_EMAILS_COUNT,"
                echo "  \"theharvester_emails_found\": $THEHARVESTER_EMAILS_COUNT,"
                echo "  \"total_emails\": $TOTAL_EMAILS_COUNT,"
                echo "  \"unique_emails\": $UNIQUE_EMAILS_COUNT,"
                echo "  \"mail_servers_found\": $MAILSERVER_COUNT,"
                echo "  \"tools_run\": \"$(selected_tools_display)\","
                echo "  \"subdomain_email_tools_run\": \"$(selected_subdomain_tools_display)\","
                write_mail_servers_json_array
                write_target_summaries_json_array
                echo "  \"duration_seconds\": $duration,"
                echo "  \"email_sources\":"
                if [ -f "$EMAIL_SOURCE_MAP_FILE" ]; then
                    sed 's/^/  /' "$EMAIL_SOURCE_MAP_FILE"
                else
                    echo "  {}"
                fi
                echo ""
                echo "}"
            } > "$file"
            ;;
    esac
    
    print_success "Results exported to $file"
}

# Function to show banner
show_banner() {
    echo -e "${PURPLE}"
    echo "╔══════════════════════════════════════════════════════════════════════════════╗"
    echo "║                                 EmailGrab                                  ║"
    echo "║                                                                              ║"
    echo "║  Copyright (c) 2026-2036 Andrea Bodei - info at andreabodei.com              ║"
    echo "║  Version: 2.0.1.202510210253                                                  ║"
    echo "║                                                                              ║"
    echo "║  This script runs the email finding tools and merges their outputs:        ║"
    echo "║  • Subdomain Discovery - Expands targets via domainscan/subdomain          ║"
    echo "║  • Mail Server Recon - Resolves MX + nmap-scans email/web ports            ║"
    echo "║  • Web Email Checker - Discovers all HTTP(S) ports and crawls websites      ║"
    echo "║  • Whois Email Checker - Extracts emails from whois data                    ║"
    echo "║  • Search Engine Email Checker - Searches Google, DuckDuckGo, Yahoo        ║"
    echo "║  • GPG/PGP Email Checker - Searches GPG key servers for emails             ║"
    echo "║  • Web Email Finder - Scrapes common pages and email patterns              ║"
    echo "║  • GitHub Email Checker - Searches public GitHub code for target emails    ║"
    echo "║  • EmailHarvester Email Checker - Uses EmailHarvester for email discovery  ║"
    echo "║  • TheHarvester Email Checker - Uses TheHarvester for email discovery      ║"
    echo "║  • Merged, deduplicated, and sorted output                                  ║"
    echo "║  • Comprehensive reporting and statistics                                   ║"
    echo "║                                                                              ║"
    echo "║  USAGE: ./run_enumeration.sh <target> [target ...] [options]                ║"
    echo "║  Default: copyright, progress bar, then compact email-first results         ║"
    echo "║                                                                              ║"
    echo "║  SECURITY NOTE: Use responsibly and in accordance with applicable laws      ║"
    echo "║  and regulations. Always obtain proper authorization before testing.        ║"
    echo "╚══════════════════════════════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

# Main execution
main() {
    # Set up trap for cleanup
    trap cleanup EXIT
    # An interrupted run is a failed run: say so, and exit non-zero so no
    # caller mistakes the truncated output for a complete result set.
    trap 'print_error "Interrupted; results are incomplete"; exit 130' INT TERM

    # Create a securely-named private temporary directory (avoids the
    # predictable /tmp/email_finders_$$ path and its symlink/race exposure),
    # then re-derive all temp file paths under it.
    if ! TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/email_finders_XXXXXX")"; then
        print_error "Failed to create secure temporary directory"
        exit 1
    fi
    chmod 700 "$TEMP_DIR" 2>/dev/null || true
    configure_temp_paths
    
    # Parse command line arguments
    if [ $# -eq 0 ]; then
        exit 0
    fi
    
    TARGETS=()
    ORIGINAL_TARGETS=()
    FINAL_SOURCE_ARGS=()
    AUTOMATIC_EMAIL_LIST_FILES=()
    : > "$TARGET_SUMMARY_FILE"
    : > "$ALL_MAILSERVER_RECON_FILE"
    : > "$DISCOVERED_SUBDOMAINS_FILE"
    : > "$SUBDOMAIN_SUMMARY_FILE"
    : > "$EMAIL_SCAN_TARGETS_FILE"
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --output|-o)
                OUTPUT_FILE="$2"
                shift 2
                ;;
            --progress-file)
                if [ $# -lt 2 ] || [ -z "${2:-}" ]; then
                    print_error "--progress-file requires a value"
                    return 2
                fi
                EMAILGRAB_PROGRESS_FILE="$2"
                shift 2
                ;;
            --log-file)
                if [ $# -lt 2 ] || [ -z "${2:-}" ]; then
                    print_error "--log-file requires a value"
                    return 2
                fi
                EMAILGRAB_LOG_FILE="$2"
                shift 2
                ;;
            --format)
                OUTPUT_FORMAT="$2"
                shift 2
                ;;
            --max-depth)
                MAX_DEPTH="$2"
                shift 2
                ;;
            --max-pages)
                MAX_PAGES="$2"
                shift 2
                ;;
            --threads)
                THREADS="$2"
                shift 2
                ;;
            --endpoint-workers)
                if [ $# -lt 2 ] || [[ ! "${2:-}" =~ ^[1-9][0-9]*$ ]]; then
                    print_error "--endpoint-workers requires a positive integer"
                    return 2
                fi
                WEB_ENDPOINT_WORKERS="$2"
                shift 2
                ;;
            --delay)
                DELAY="$2"
                shift 2
                ;;
            --tool-timeout)
                if ! [[ "$2" =~ ^[0-9]+$ ]]; then
                    print_error "--tool-timeout expects a whole number of seconds (0 disables the bound)"
                    exit 1
                fi
                TOOL_TIMEOUT="$2"
                shift 2
                ;;
            --engines)
                SEARCH_ENGINES="$2"
                shift 2
                ;;
            --tools)
                REQUESTED_TOOLS="$2"
                shift 2
                ;;
            --skip-tools)
                SKIPPED_TOOLS="$2"
                shift 2
                ;;
            --full)
                FULL_MODE=true
                shift
                ;;
            --insecure)
                SEARCH_INSECURE=true
                shift
                ;;
            --tor)
                TOR_ENABLED=true
                shift
                ;;
            --verbose|-v)
                VERBOSE=true
                SILENT=false
                shift
                ;;
            --debug)
                DEBUG=true
                VERBOSE=true
                SILENT=false
                shift
                ;;
            --silent)
                SILENT=true
                shift
                ;;
            --help|-h)
                show_usage
                exit 0
                ;;
            --banner)
                show_banner
                exit 0
                ;;
            -*)
                print_error "Unknown option: $1"
                show_usage
                exit 1
                ;;
            *)
                TARGETS+=("$1")
                shift
                ;;
        esac
    done
    
    if [[ ! "$WEB_ENDPOINT_WORKERS" =~ ^[1-9][0-9]*$ ]]; then
        print_error "EMAILGRAB_ENDPOINT_WORKERS must be a positive integer"
        return 2
    fi

    ORIGINAL_TARGETS=("${TARGETS[@]}")
    ORIGINAL_TARGET_COUNT="${#ORIGINAL_TARGETS[@]}"
    if [ "$ORIGINAL_TARGET_COUNT" -eq 0 ]; then
        print_error "At least one target is required"
        echo "Copyright (c) 2026-2036 Andrea Bodei - info at andreabodei.com"
        show_usage
        exit 1
    fi
    build_original_targets_display
    
    # Validate output format
    if [[ ! "$OUTPUT_FORMAT" =~ ^(txt|csv|json)$ ]]; then
        print_error "Invalid output format: $OUTPUT_FORMAT. Must be txt, csv, or json."
        exit 1
    fi

    if ! validate_explicit_output_collision; then
        exit 1
    fi
    if ! initialize_automatic_email_lists; then
        print_error "Failed to initialize automatic email-list output"
        exit 1
    fi

    configure_tool_selection
    if [ "$FULL_MODE" = true ]; then
        # Full mode always includes one domainscan expansion pass, while the
        # enabled email collectors still honor --tools/--skip-tools.
        RUN_SUBDOMAINS=true
    fi

    if [ "$TOR_ENABLED" = true ]; then
        if ! command -v torproxy >/dev/null 2>&1; then
            print_error "--tor requires the torproxy command"
            exit 1
        fi
        if [ "$VERBOSE" = true ]; then
            print_status "Routing scanner connections through Tor SOCKS proxy at 127.0.0.1:9050"
        fi
    fi
    
    # Ensure verbose/debug always overrides silent
    if [ "$VERBOSE" = true ] || [ "$DEBUG" = true ]; then
        SILENT=false
    fi

    if ! initialize_runtime_log; then
        print_error "Failed to initialize runtime log and progress paths"
        return 1
    fi

    # Show banner unless silent
    if [ "$SILENT" = true ]; then
        echo "EmailGrab"
        echo "Copyright (c) 2026-2036 Andrea Bodei - info at andreabodei.com"
    else
        show_banner
    fi
    
    # Check virtual environments
    check_virtual_envs
    
    if [ "$ORIGINAL_TARGET_COUNT" -gt 1 ]; then
        print_status "Starting comprehensive email discovery for $ORIGINAL_TARGET_COUNT original targets: $ORIGINAL_TARGETS_DISPLAY"
    else
        print_status "Starting comprehensive email discovery for: $ORIGINAL_TARGETS_DISPLAY"
    fi
    print_status "Tools selected: $(selected_tools_display)"
    if [ "$SEARCH_INSECURE" = true ]; then
        print_warning "Search engine TLS certificate verification is disabled by --insecure"
    fi
    maybe_blank_line

    TARGETS=("${ORIGINAL_TARGETS[@]}")
    TARGET_COUNT="$ORIGINAL_TARGET_COUNT"
    build_targets_display

    CURRENT_STEP=0
    TOTAL_STEPS=$((EMAIL_TOOL_STEPS * ORIGINAL_TARGET_COUNT))
    if [ "$RUN_SUBDOMAINS" = true ]; then
        TOTAL_STEPS=$((TOTAL_STEPS + ORIGINAL_TARGET_COUNT))
    fi
    progress_init

    local target_index=1
    local target_item
    for target_item in "${ORIGINAL_TARGETS[@]}"; do
        if ! run_target_workflow "$target_item" "$target_index"; then
            exit 1
        fi
        target_index=$((target_index + 1))
    done

    if [ "$RUN_SUBDOMAINS" = true ]; then
        print_status "Running subdomain discovery after original target email discovery"
        expand_targets_with_subdomains
        if [ "$SUBDOMAIN_COUNT" -gt 0 ]; then
            print_status "Expanded email scan to $TARGET_COUNT target(s) after discovering $SUBDOMAIN_COUNT subdomain(s)"
        fi

        TOTAL_STEPS=$((CURRENT_STEP + $(total_new_subdomain_tool_steps)))
        progress_set_expanded_total "$(total_new_subdomain_tool_steps)"

        target_index=1
        for target_item in "${TARGETS[@]}"; do
            if ! is_original_scan_target "$target_item"; then
                if ! run_target_workflow "$target_item" "$target_index"; then
                    exit 1
                fi
            fi
            target_index=$((target_index + 1))
        done
    fi

    WEB_EMAILS_COUNT="$AGG_WEB_EMAILS_COUNT"
    WHOIS_EMAILS_COUNT="$AGG_WHOIS_EMAILS_COUNT"
    SEARCH_EMAILS_COUNT="$AGG_SEARCH_EMAILS_COUNT"
    GPG_EMAILS_COUNT="$AGG_GPG_EMAILS_COUNT"
    WEBFINDER_EMAILS_COUNT="$AGG_WEBFINDER_EMAILS_COUNT"
    GITHUB_EMAILS_COUNT="$AGG_GITHUB_EMAILS_COUNT"
    EXTRA_EMAILS_COUNT="$AGG_EXTRA_EMAILS_COUNT"
    EMAILHARVESTER_EMAILS_COUNT="$AGG_EMAILHARVESTER_EMAILS_COUNT"
    THEHARVESTER_EMAILS_COUNT="$AGG_THEHARVESTER_EMAILS_COUNT"
    MAILSERVER_COUNT="$AGG_MAILSERVER_COUNT"
    MAILSERVER_HOSTS=("${ALL_MAILSERVER_HOSTS[@]}")

    merge_emails
    if ! write_automatic_email_lists; then
        print_error "Failed to write automatic email-only output"
        exit 1
    fi
    maybe_blank_line
    if ! generate_output; then
        print_error "Failed to generate EmailGrab output"
        return 1
    fi
    progress_complete
}

# Run main function unless the script is explicitly sourced for local tests.
if [ "${EMAILGRAB_SOURCE_ONLY:-false}" != true ]; then
    EMAILGRAB_METADATA_ONLY=0
    for emailgrab_arg in "$@"; do
        case "$emailgrab_arg" in
            -h|--help) EMAILGRAB_METADATA_ONLY=1 ;;
        esac
    done
    if [[ "$EMAILGRAB_METADATA_ONLY" != 1 ]] &&
       { [[ -z "${EMAILGRAB_RUNTIME_UID:-}" ]] ||
         [[ "$(/usr/bin/id -u)" != "$EMAILGRAB_RUNTIME_UID" ]] ||
         [[ "${VANTAGE_DISPATCHED:-0}" != 1 ]]; }; then
        if [[ -f /usr/bin/infra-scan-main && ! -L /usr/bin/infra-scan-main &&
              -x /usr/bin/infra-scan-main ]]; then
            exec /usr/bin/infra-scan-main emailgrab "$@"
        fi
        printf 'emailgrab: trusted /usr/bin/infra-scan-main is not installed\n' >&2
        exit 77
    fi
    main "$@"
fi
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
