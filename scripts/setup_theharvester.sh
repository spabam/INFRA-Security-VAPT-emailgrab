#!/usr/bin/env bash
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

# Install upstream theHarvester in its documented isolated application environment.
# Copyright (c) 2015-2035 Andrea Bodei <info@andreabodei.com>
set -Eeuo pipefail

EMAILGRAB_SETUP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=setup_runtime.sh
. "${EMAILGRAB_SETUP_DIR}/setup_runtime.sh"
emailgrab_setup_begin || exit $?
unset EMAILGRAB_SETUP_DIR

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

THEHARVESTER_SOURCE_URL="https://github.com/laramies/theHarvester.git"
ACTUAL_USER_HOME=""
USER_LOCAL_BIN=""
THEHARVESTER_VENV_DIR=""
SOURCE_TMP=""

print_status() {
    echo -e "${BLUE}[INFO]${NC} $*"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $*"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $*"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $*" >&2
}

usage() {
    cat <<'EOF'
Usage: ./scripts/setup_theharvester.sh

Installs the upstream laramies/theHarvester project in its dedicated VANTAGE
application environment and exposes its exact case-sensitive console command as
/home/aiuser/.local/bin/theHarvester.
EOF
}

resolve_actual_user() {
    ACTUAL_USER_HOME="$VANTAGE_RUNTIME_HOME"
    USER_LOCAL_BIN="${ACTUAL_USER_HOME}/.local/bin"
    THEHARVESTER_VENV_DIR="${VANTAGE_RUNTIME_XDG_DATA_HOME}/vantage/theharvester/venv"
}

run_as_actual_user() {
    vantage_run_as_runtime_user "$@"
}

run_privileged() {
    if [[ "${EUID}" -eq 0 ]]; then
        "$@"
    elif command -v sudo >/dev/null 2>&1; then
        sudo "$@"
    else
        print_error "Root privileges are required to install missing system packages"
        return 1
    fi
}

install_apt_packages() {
    command -v apt-get >/dev/null 2>&1 || {
        print_error "apt-get is unavailable; install these prerequisites manually: $*"
        return 1
    }
    run_privileged apt-get update
    run_privileged apt-get install -y "$@"
}

ensure_prerequisites() {
    local -a packages=()

    [[ -x /usr/bin/python3 ]] || {
        print_error 'The suite Python runtime /usr/bin/python3 is unavailable'
        return 69
    }
    command -v git >/dev/null 2>&1 || packages+=(git)
    if ((${#packages[@]} > 0)); then
        print_status "Installing missing system prerequisites: ${packages[*]}"
        install_apt_packages "${packages[@]}"
    fi
}

ensure_theharvester_venv() {
    if [[ -x "${THEHARVESTER_VENV_DIR}/bin/python" ]]; then
        return 0
    fi

    print_status "Creating isolated theHarvester environment at ${THEHARVESTER_VENV_DIR}"
    run_as_actual_user /usr/bin/python3 -m venv "${THEHARVESTER_VENV_DIR}"
}

theharvester_works() {
    [[ -x "${THEHARVESTER_VENV_DIR}/bin/theHarvester" ]] &&
        run_as_actual_user "${THEHARVESTER_VENV_DIR}/bin/theHarvester" --help >/dev/null 2>&1
}

expose_theharvester_command() {
    run_as_actual_user mkdir -p "${USER_LOCAL_BIN}"
    run_as_actual_user ln -sfn \
        "${THEHARVESTER_VENV_DIR}/bin/theHarvester" \
        "${USER_LOCAL_BIN}/theHarvester"
    run_as_actual_user "${USER_LOCAL_BIN}/theHarvester" --help >/dev/null 2>&1
}

cleanup() {
    local status=$?
    trap - EXIT INT TERM
    set +e
    vi_native_finalize_begin "$status" theharvester.cleanup || status=$?
    if [[ -n "${SOURCE_TMP}" && -d "${SOURCE_TMP}" ]]; then
        run_as_actual_user rm -rf -- "${SOURCE_TMP}" >/dev/null 2>&1 || true
    fi
    vi_native_finalize_end "$status" 0 || status=$?
    exit "$status"
}

install_theharvester() {
    if theharvester_works; then
        vi_native_phase_begin configure theharvester.command
        expose_theharvester_command
        vi_native_phase_end
        vi_native_phase_begin verify theharvester.environment
        run_as_actual_user "${THEHARVESTER_VENV_DIR}/bin/python" -m pip check
        vi_native_phase_end
        print_success "Upstream theHarvester is already installed in ${THEHARVESTER_VENV_DIR}"
        return 0
    fi

    print_status "Cloning upstream laramies/theHarvester"
    vi_native_phase_begin acquire theharvester.source
    SOURCE_TMP="$(run_as_actual_user mktemp -d /tmp/theharvester.XXXXXX)"
    run_as_actual_user git clone --depth 1 "${THEHARVESTER_SOURCE_URL}" "${SOURCE_TMP}"
    vi_native_phase_end

    vi_native_phase_begin dependencies theharvester.python
    print_status "Installing upstream theHarvester into its isolated application environment"
    run_as_actual_user env PIP_REQUIRE_VIRTUALENV=1 \
        "${THEHARVESTER_VENV_DIR}/bin/python" -m pip install --upgrade pip
    run_as_actual_user env PIP_REQUIRE_VIRTUALENV=1 \
        "${THEHARVESTER_VENV_DIR}/bin/python" -m pip install --upgrade "${SOURCE_TMP}"
    vi_native_phase_end

    vi_native_phase_begin verify theharvester.command
    theharvester_works || {
        print_error "The upstream install did not provide a working theHarvester command"
        return 1
    }
    expose_theharvester_command
    run_as_actual_user "${THEHARVESTER_VENV_DIR}/bin/python" -m pip check
    vi_native_phase_end
    print_success "Installed upstream theHarvester in ${THEHARVESTER_VENV_DIR}"
}

main() {
    case "${1:-}" in
        -h|--help)
            usage
            return 0
            ;;
        "") ;;
        *)
            print_error "Unknown option: $1"
            usage >&2
            return 1
            ;;
    esac

    resolve_actual_user
    trap cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    vi_native_phase_begin dependencies prerequisites
    ensure_prerequisites
    run_as_actual_user mkdir -p "$(dirname "${THEHARVESTER_VENV_DIR}")" "${USER_LOCAL_BIN}"
    ensure_theharvester_venv
    vi_native_phase_end
    install_theharvester

    echo
    print_success "theHarvester setup completed"
    echo "Environment: ${THEHARVESTER_VENV_DIR}"
    echo "Command:     ${USER_LOCAL_BIN}/theHarvester"
    if [[ ":${PATH}:" != *":${USER_LOCAL_BIN}:"* ]]; then
        print_warning "Add ${USER_LOCAL_BIN} to PATH before running EmailGrab"
    fi
}

main "$@"
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
