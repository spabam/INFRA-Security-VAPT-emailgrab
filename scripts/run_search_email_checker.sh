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

# Search Engine Email Checker Runner Script
# =========================================
#
# Copyright (c) 2015-2035 Andrea Bodei
# Email: info@andreabodei.com
# Version: 2.0.1.202510210253
#
# This script activates the Search Engine Email Checker virtual environment and runs the
# search engine email checker tool with all provided command line arguments.
#
# WHAT THIS SCRIPT DOES:
# =====================
# 1. Checks if the Search Engine Email Checker virtual environment exists
# 2. Activates the virtual environment
# 3. Runs the search engine email checker with all provided arguments
# 4. Passes through all command line arguments to the Python script
#
# USAGE:
# ======
# ./run_search_email_checker.sh <domain> [options]
#
# EXAMPLES:
# =========
# ./run_search_email_checker.sh example.com
# ./run_search_email_checker.sh example.com google.com github.com
# ./run_search_email_checker.sh example.com --output emails.txt
# ./run_search_email_checker.sh example.com --engines google,duckduckgo
# ./run_search_email_checker.sh --banner
#
# REQUIREMENTS:
# ============
# - Virtual environment must be set up using ./setup_search.sh first
# - Search Engine Email Checker Python script must be present
#
# LICENSE:
# ========
# This script is provided as-is for educational and security assessment purposes.
# Use responsibly and in accordance with applicable laws and regulations.

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPT="$SCRIPT_DIR/search_email_checker.py"
# shellcheck source=setup_runtime.sh
# shellcheck disable=SC1091
. "$SCRIPT_DIR/setup_runtime.sh"

show_usage() {
    cat <<EOF
Search Engine Email Checker Runner Script
=========================================

Usage:
  $0 <domain> [options]
  $0 -h|--help

Options are passed through to search_email_checker.py.
EOF
}

if [ $# -eq 0 ]; then
    exit 0
fi

if [ "$1" = "--help" ] || [ "$1" = "-h" ]; then
    show_usage
    exit 0
fi

emailgrab_collector_require_dispatched_aiuser || exit $?

# Use EmailGrab's fixed-account virtual environment (outside Dropbox).
VENV_DIR="$EMAILGRAB_VENV_DIR"

# Check if virtual environment exists
if [ ! -d "$VENV_DIR" ]; then
    echo "Virtual environment not found. Please run ./setup_search.sh first."
    exit 1
fi

# Run directly so activation cannot select a different interpreter.
exec "$VENV_DIR/bin/python" "$PYTHON_SCRIPT" "$@"
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
