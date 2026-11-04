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

# EmailHarvester Email Checker Setup Script
# =========================================
# Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com
# Version: 2.0.1.202510210253
# 
# This script sets up the EmailHarvester email checker environment.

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

echo -e "${BLUE}╔══════════════════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                    EmailHarvester Email Checker Setup                      ║${NC}"
echo -e "${BLUE}║                                                                              ║${NC}"
echo -e "${BLUE}║  Copyright (c) 2015-2035 Andrea Bodei - info@andreabodei.com                ║${NC}"
echo -e "${BLUE}║  Version: 2.0.1.202510210253                                                  ║${NC}"
echo -e "${BLUE}║                                                                              ║${NC}"
echo -e "${BLUE}║  This script sets up the EmailHarvester email checker environment.          ║${NC}"
echo -e "${BLUE}║                                                                              ║${NC}"
echo -e "${BLUE}║  SECURITY NOTE: Use responsibly and in accordance with applicable laws      ║${NC}"
echo -e "${BLUE}║  and regulations. Always obtain proper authorization before testing.        ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check if Python 3 is available
echo -e "${BLUE}🔍 Checking Python 3 installation...${NC}"
if [[ -x /usr/bin/python3 ]]; then
    PYTHON_VERSION=$(vantage_run_as_runtime_user /usr/bin/python3 --version 2>&1 | cut -d' ' -f2)
    echo -e "${GREEN}✅ Python 3 found: $PYTHON_VERSION${NC}"
else
    echo -e "${RED}❌ Python 3 is not installed${NC}"
    echo -e "${YELLOW}💡 Please install Python 3.6 or higher${NC}"
    exit 1
fi

# Use EmailGrab's component-owned virtual environment (outside Dropbox).
VENV_DIR="$EMAILGRAB_VENV_DIR"

# Create virtual environment if it doesn't exist
vi_native_phase_begin dependencies python
if [ ! -x "$VENV_DIR/bin/python" ]; then
    echo -e "${BLUE}📦 Creating EmailGrab virtual environment...${NC}"
    emailgrab_create_runtime_venv
    echo -e "${GREEN}✅ Virtual environment created${NC}"
fi

# Install required Python packages
echo -e "${BLUE}📦 Installing required Python packages...${NC}"

# Check if requests is already installed
if emailgrab_runtime_python -c "import requests" 2>/dev/null; then
    echo -e "${GREEN}✅ requests library already installed${NC}"
else
    echo -e "${YELLOW}📥 Installing requests library...${NC}"
    emailgrab_runtime_python -m pip install requests
    echo -e "${GREEN}✅ requests library installed${NC}"
fi

# Install EmailHarvester
echo -e "${BLUE}📦 Installing EmailHarvester...${NC}"
if [ -x "$VENV_DIR/bin/emailharvester" ] || emailgrab_runtime_python -c "import emailharvester" 2>/dev/null; then
    echo -e "${GREEN}✅ EmailHarvester already installed${NC}"
else
    echo -e "${YELLOW}📥 Installing EmailHarvester...${NC}"
    emailgrab_runtime_python -m pip install emailharvester
    echo -e "${GREEN}✅ EmailHarvester installed${NC}"
fi

# Verify installation
vi_native_phase_end
vi_native_phase_begin verify emailharvester.checker
echo -e "${BLUE}🔍 Verifying installation...${NC}"

# Test Python script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPT="$SCRIPT_DIR/emailharvester_checker.py"

if [ -f "$PYTHON_SCRIPT" ]; then
    echo -e "${GREEN}✅ EmailHarvester checker script found${NC}"
    
    # Test script execution
    if emailgrab_runtime_python "$PYTHON_SCRIPT" --banner >/dev/null 2>&1; then
        echo -e "${GREEN}✅ EmailHarvester checker script is working${NC}"
    else
        echo -e "${RED}❌ EmailHarvester checker script has issues${NC}"
        exit 1
    fi
else
    echo -e "${RED}❌ EmailHarvester checker script not found${NC}"
    exit 1
fi

# Test runner script
RUNNER_SCRIPT="$SCRIPT_DIR/run_emailharvester_checker.sh"

if [ -f "$RUNNER_SCRIPT" ]; then
    echo -e "${GREEN}✅ EmailHarvester checker runner script found${NC}"
    
    # Make runner script executable
    chmod +x "$RUNNER_SCRIPT"
    echo -e "${GREEN}✅ EmailHarvester checker runner script is executable${NC}"
else
    echo -e "${RED}❌ EmailHarvester checker runner script not found${NC}"
    exit 1
fi

# Test EmailHarvester installation
echo -e "${BLUE}🔍 Testing EmailHarvester installation...${NC}"
if command -v emailharvester &> /dev/null; then
    echo -e "${GREEN}✅ EmailHarvester is accessible${NC}"
else
    echo -e "${YELLOW}⚠️  EmailHarvester not found in PATH${NC}"
    echo -e "${BLUE}💡 You may need to add ~/.local/bin to your PATH${NC}"
    echo -e "${BLUE}   Add this to your ~/.bashrc: export PATH=\$PATH:~/.local/bin${NC}"
fi
emailgrab_runtime_python -m pip check
vi_native_phase_end

echo ""
echo -e "${GREEN}🎉 EmailHarvester Email Checker setup completed successfully!${NC}"
echo ""
echo -e "${BLUE}📋 USAGE EXAMPLES:${NC}"
echo -e "${YELLOW}  # Basic EmailHarvester email search${NC}"
echo -e "  ./run_emailharvester_checker.sh example.com"
echo ""
echo -e "${YELLOW}  # With output file${NC}"
echo -e "  ./run_emailharvester_checker.sh example.com --output emails.txt"
echo ""
echo -e "${YELLOW}  # JSON output${NC}"
echo -e "  ./run_emailharvester_checker.sh example.com --output emails.json"
echo ""
echo -e "${YELLOW}  # Verbose output${NC}"
echo -e "  ./run_emailharvester_checker.sh example.com --verbose"
echo ""
echo -e "${YELLOW}  # Show banner${NC}"
echo -e "  ./run_emailharvester_checker.sh --banner"
echo ""
echo -e "${BLUE}📚 For more information, run:${NC}"
echo -e "  ./run_emailharvester_checker.sh --help"
echo ""
echo -e "${GREEN}✅ Setup complete! You can now use the EmailHarvester Email Checker.${NC}"
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
