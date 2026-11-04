#!/usr/bin/env bash
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
# Fixed-account guard shared by EmailGrab's standalone dependency setup tools.

emailgrab_load_runtime_identity() {
    local script_dir=""
    local checkout_helper=""
    local helper="${VANTAGE_RUNTIME_IDENTITY_HELPER:-}"

    script_dir="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)" ||
        return 73
    checkout_helper="${script_dir}/../../../../.runtime_identity.sh"
    if [[ -z "$helper" || ! -f "$helper" || -L "$helper" ]]; then
        if [[ -f /usr/libexec/vantage/runtime-identity.sh &&
              ! -L /usr/libexec/vantage/runtime-identity.sh ]]; then
            helper=/usr/libexec/vantage/runtime-identity.sh
        else
            helper="$checkout_helper"
        fi
    fi
    [[ -f "$helper" && ! -L "$helper" && -r "$helper" ]] || {
        printf 'EmailGrab: shared runtime identity helper is unavailable\n' >&2
        return 69
    }
    # shellcheck source=/dev/null
    source "$helper"
}

emailgrab_setup_require_aiuser() {
    emailgrab_load_runtime_identity || return
    vantage_runtime_assert_current_user || {
        printf '%s\n' \
            'EmailGrab dependency setup must run through the shared aiuser runtime helper.' >&2
        return 77
    }
    export HOME="$VANTAGE_RUNTIME_HOME" USER="$VANTAGE_RUNTIME_USER"
    export LOGNAME="$VANTAGE_RUNTIME_USER"
    export EMAILGRAB_VENV_DIR="${VANTAGE_RUNTIME_XDG_DATA_HOME}/vantage/emailgrab/venv"
    export PATH="${EMAILGRAB_VENV_DIR}/bin:${VANTAGE_RUNTIME_PATH}"
    export VIRTUAL_ENV="$EMAILGRAB_VENV_DIR"
    export PYTHONNOUSERSITE=1 PIP_REQUIRE_VIRTUALENV=1
    export PIP_DISABLE_PIP_VERSION_CHECK=1
    unset PYTHONHOME PYTHONPATH
}

emailgrab_setup_finish() {
    local status="${1:-0}"
    trap - EXIT
    if declare -F vi_native_phase_finish >/dev/null 2>&1; then
        vi_native_phase_finish "$status" || status=$?
    fi
    exit "$status"
}

emailgrab_setup_begin() {
    local support="" directory
    if ! declare -F vi_native_phase_begin >/dev/null 2>&1; then
        directory="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)" || return 73
        for support in "$directory/.installer_native_phases.sh" \
            "$directory/../../../../orchestra/suite-installer/lib/native_phases.sh"; do
            if [[ -f "$support" && ! -L "$support" && -r "$support" ]]; then
                # A packaged private copy is generated from the same canonical
                # source-safe API as checkout installations, never a fork.
                # shellcheck source=/dev/null
                source "$support" || return $?
                break
            fi
        done
    fi
    declare -F vi_native_phase_begin >/dev/null 2>&1 || return 69
    if ! declare -F vi_event >/dev/null 2>&1; then
        vi_event() {
            printf '%s [%s] %s/%s %s %s (code=%s)\n' "$(date -u +%FT%TZ)" \
                "$1" "${VI_COMPONENT_ID:-info.emailgrab.setup}" "${VI_PHASE:-inspect}" \
                "$2" "$5" "$4" >&2
        }
    fi
    trap 'emailgrab_setup_finish "$?"' EXIT
    vi_native_phase_begin preflight identity || return $?
    emailgrab_setup_require_aiuser || return $?
    vi_native_phase_end
}

# Internal collectors enter through /usr/bin/emailgrab with the dispatcher's
# runtime marker; standalone dependency setup has its separate installer gate.
emailgrab_collector_require_dispatched_aiuser() {
    emailgrab_load_runtime_identity || return
    if ! vantage_runtime_assert_current_user ||
       [[ "${VANTAGE_DISPATCHED:-0}" != 1 ]]; then
        printf '%s\n' \
            'EmailGrab collector: scans must enter through /usr/bin/emailgrab and the aiuser dispatcher' >&2
        return 77
    fi

    export HOME="$VANTAGE_RUNTIME_HOME" USER="$VANTAGE_RUNTIME_USER"
    export LOGNAME="$VANTAGE_RUNTIME_USER"
    export EMAILGRAB_VENV_DIR="${VANTAGE_RUNTIME_XDG_DATA_HOME}/vantage/emailgrab/venv"
    export PATH="${EMAILGRAB_VENV_DIR}/bin:${VANTAGE_RUNTIME_PATH}"
    export VIRTUAL_ENV="$EMAILGRAB_VENV_DIR"
    export PYTHONNOUSERSITE=1 PIP_REQUIRE_VIRTUALENV=1
    export PIP_DISABLE_PIP_VERSION_CHECK=1
    unset PYTHONHOME PYTHONPATH
}

emailgrab_create_runtime_venv() {
    [[ "${VI_DEPENDENCY_FATAL_STATUS:-0}" == 0 ]] || return "$VI_DEPENDENCY_FATAL_STATUS"
    [[ -x /usr/bin/python3 ]] || return 69
    [[ -n "${EMAILGRAB_VENV_DIR:-}" ]] || return 77
    vantage_run_as_runtime_user /usr/bin/python3 -m venv \
        "$EMAILGRAB_VENV_DIR"
}

emailgrab_runtime_python() {
    [[ "${VI_DEPENDENCY_FATAL_STATUS:-0}" == 0 ]] || return "$VI_DEPENDENCY_FATAL_STATUS"
    [[ -x "${EMAILGRAB_VENV_DIR:-}/bin/python" ]] || return 69
    vantage_run_as_runtime_user "$EMAILGRAB_VENV_DIR/bin/python" "$@"
}
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
