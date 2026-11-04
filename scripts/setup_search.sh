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

# Search Engine Email Checker Setup Script
# ========================================
#
# Copyright (c) 2015-2035 Andrea Bodei
# Email: info@andreabodei.com
# Version: 2.0.1.202510210253
#
# This script sets up the Search Engine Email Checker in EmailGrab's scoped environment.
#
# WHAT THIS SCRIPT DOES:
# =====================
# 1. Creates EmailGrab's VANTAGE-owned virtual environment when needed
# 2. Installs all required dependencies from requirements.txt
# 3. Provides usage instructions for the Search Engine Email Checker
#
# USAGE:
# ======
# ./setup_search.sh
#
# REQUIREMENTS:
# ============
# - Python 3.6+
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

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
    echo -e "${YELLOW}$1${NC}"
}

# Check if Python is installed
if [[ ! -x /usr/bin/python3 ]]; then
    print_error "Python 3 is not installed. Please install Python 3.6 or higher."
    exit 1
fi

print_header "Search Engine Email Checker Setup"
echo "========================================"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REQUIREMENTS_FILE="${PROJECT_DIR}/data/requirements.txt"

# Use EmailGrab's component-owned virtual environment (outside Dropbox).
VENV_DIR="$EMAILGRAB_VENV_DIR"

# Create virtual environment if it doesn't exist
vi_native_phase_begin dependencies python
print_status "Setting up EmailGrab virtual environment..."
if [ ! -x "$VENV_DIR/bin/python" ]; then
    print_status "Creating EmailGrab virtual environment..."
    if ! emailgrab_create_runtime_venv; then
        print_error "Failed to create virtual environment"
        exit 1
    fi
    print_success "Virtual environment created successfully"
else
    print_status "Using existing EmailGrab virtual environment"
fi

# Upgrade pip
print_status "Upgrading pip..."
emailgrab_runtime_python -m pip install --upgrade pip

# Install dependencies
print_status "Installing dependencies..."
if emailgrab_runtime_python -m pip install -r "$REQUIREMENTS_FILE"; then
    print_success "Dependencies installed successfully"
else
    print_error "Failed to install dependencies"
    exit 1
fi
vi_native_phase_end
vi_native_phase_begin verify search.checker
emailgrab_runtime_python "$SCRIPT_DIR/search_email_checker.py" --banner >/dev/null
emailgrab_runtime_python -m pip check
vi_native_phase_end

print_success "Setup complete! To use the search engine email checker:"
echo ""
echo "1. Use the run script (recommended):"
echo "   ./run_search_email_checker.sh <domain>"
echo ""
echo "2. For source-tree maintenance, run from the VAPT root through the helper:"
echo "   /usr/bin/emailgrab --tools search <domain>"
echo ""
echo "3. Examples:"
echo "   ./run_search_email_checker.sh example.com"
echo "   ./run_search_email_checker.sh example.com google.com github.com"
echo "   ./run_search_email_checker.sh example.com --output emails.txt"
echo "   ./run_search_email_checker.sh --banner"
echo ""
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
