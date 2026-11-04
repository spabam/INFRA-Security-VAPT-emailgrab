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

# Whois Email Checker Setup Script
# ================================
#
# Copyright (c) 2015-2035 Andrea Bodei
# Email: info@andreabodei.com
# Version: 2.0.1.202510210253
#
# This script sets up the Whois Email Checker in EmailGrab's scoped environment.
#
# WHAT THIS SCRIPT DOES:
# =====================
# 1. Creates the shared aiuser virtual environment when needed
# 2. Installs all required dependencies from requirements.txt
# 3. Provides usage instructions for the Whois Email Checker
#
# USAGE:
# ======
# ./setup_whois.sh
#
# REQUIREMENTS:
# ============
# - Python 3.6+
# - pip package manager
# - whois command-line tool
# - Internet connection for downloading dependencies
#
# LICENSE:
# ========
# This script is provided as-is for educational and security assessment purposes.
# Use responsibly and in accordance with applicable laws and regulations.

set -Eeuo pipefail

EMAILGRAB_SETUP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=setup_runtime.sh
. "${EMAILGRAB_SETUP_DIR}/setup_runtime.sh"
emailgrab_setup_begin || exit $?
unset EMAILGRAB_SETUP_DIR

echo "Whois Email Checker Setup"
echo "========================="

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REQUIREMENTS_FILE="${PROJECT_DIR}/data/requirements.txt"

# Check if whois command is available
if ! command -v whois &> /dev/null; then
    echo "Warning: whois command not found. Please install whois package:"
    echo "  Ubuntu/Debian: sudo apt-get install whois"
    echo "  CentOS/RHEL: sudo yum install whois"
    echo "  macOS: brew install whois"
    echo ""
fi

# Use EmailGrab's component-owned virtual environment (outside Dropbox).
VENV_DIR="$EMAILGRAB_VENV_DIR"

# Check if virtual environment exists (create if needed)
vi_native_phase_begin dependencies python
if [ ! -x "$VENV_DIR/bin/python" ]; then
    echo "Creating EmailGrab virtual environment..."
    emailgrab_create_runtime_venv
fi

# Install through the component environment's interpreter.
echo "Installing dependencies..."
emailgrab_runtime_python -m pip install -r "$REQUIREMENTS_FILE"
vi_native_phase_end
vi_native_phase_begin verify whois.checker
emailgrab_runtime_python "$SCRIPT_DIR/whois_email_checker.py" --banner >/dev/null
emailgrab_runtime_python -m pip check
vi_native_phase_end

echo ""
echo "Setup complete! To use the whois email checker:"
echo ""
echo "1. Use the run script (recommended):"
echo "   ./run_whois_email_checker.sh <domain>"
echo ""
echo "2. For source-tree maintenance, run from the VAPT root through the helper:"
echo "   /usr/bin/emailgrab --tools whois <domain>"
echo ""
echo "3. Examples:"
echo "   ./run_whois_email_checker.sh example.com"
echo "   ./run_whois_email_checker.sh example.com google.com github.com"
echo "   ./run_whois_email_checker.sh example.com --output emails.txt"
echo "   ./run_whois_email_checker.sh --banner"
echo ""
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
