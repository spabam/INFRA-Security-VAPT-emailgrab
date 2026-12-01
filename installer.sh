#!/usr/bin/env bash
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    printf '%s\n' 'Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com'
fi
# VANTAGE_VAPT_CONTAINER_DELEGATION: on a host this project is deployed as
# its VAPT container (containers/delegate.sh); VAPT_NATIVE_INSTALL=1 forces native.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    __vapt_dir="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
    for __vapt_root in "$__vapt_dir" "$__vapt_dir/.." "$__vapt_dir/../.." "$__vapt_dir/../../.."; do
        if [[ -f "$__vapt_root/containers/delegate.sh" && -f "$__vapt_root/containers/services.tsv" ]]; then
            source "$__vapt_root/containers/delegate.sh" vapt-osint "$@"
            break
        fi
    done
    unset __vapt_dir __vapt_root
fi
# VANTAGE_INSTALLER_FRAMEWORK_ENTRY
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    case "${BASH_SOURCE[0]}" in */*) __vi_source_dir="${BASH_SOURCE[0]%/*}" ;; *) __vi_source_dir=. ;; esac
    __vi_probe="$(cd -P -- "$__vi_source_dir" && pwd)" || exit 73
    __vi_bootstrap=""
    while [[ "$__vi_probe" != / ]]; do
        __vi_candidate="$__vi_probe/orchestra/suite-installer/lib/bootstrap.sh"
        if [[ -f "$__vi_candidate" && ! -L "$__vi_candidate" ]]; then
            __vi_bootstrap="$__vi_candidate"; break
        fi
        __vi_probe="${__vi_probe%/*}"
        [[ -n "$__vi_probe" ]] || __vi_probe=/
    done
    [[ -n "$__vi_bootstrap" ]] || { printf 'Error: installer framework is missing; no installation started.\n' >&2; exit 69; }
    # shellcheck source=/dev/null
    source "$__vi_bootstrap" || exit $?
    export VI_NOTICE_SHOWN=1
    vi_entrypoint info.emailgrab "${BASH_SOURCE[0]}" "$@" || exit $?
    set -- "${VI_NATIVE_ARGS[@]}"
    unset __vi_probe __vi_candidate __vi_bootstrap __vi_source_dir
fi
# VANTAGE_INSTALLER_FRAMEWORK_ENTRY_END
# VANTAGE_INSTALLER_OWNERSHIP_BOOTSTRAP
# Capture the real invoking account before any sudo operation and bind ownership
# restoration to this installer directory's original device/inode.
__vantage_ownership_source="${BASH_SOURCE[0]:-$0}"
if [[ "$__vantage_ownership_source" == */* ]]; then
    __vantage_ownership_source_dir="${__vantage_ownership_source%/*}"
else
    __vantage_ownership_source_dir=.
fi
__vantage_ownership_dir="$(
    cd -P -- "$__vantage_ownership_source_dir" 2>/dev/null && pwd
)"
__vantage_ownership_probe="$__vantage_ownership_dir"
while [[ "$__vantage_ownership_probe" != / ]]; do
    if [[ -f "$__vantage_ownership_probe/.installer_ownership.sh" &&
          ! -L "$__vantage_ownership_probe/.installer_ownership.sh" ]]; then
        # shellcheck source=/dev/null
        source "$__vantage_ownership_probe/.installer_ownership.sh"
        break
    fi
    __vantage_ownership_probe="${__vantage_ownership_probe%/*}"
    [[ -n "$__vantage_ownership_probe" ]] || __vantage_ownership_probe=/
done
if ! declare -F vantage_capture_original_identity >/dev/null 2>&1; then
    printf 'Error: shared installer ownership helper was not found for %s\n' \
        "$__vantage_ownership_dir" >&2
    exit 69
fi
vantage_capture_original_identity || exit $?
vantage_arm_installer_ownership "$__vantage_ownership_dir" || exit $?
unset __vantage_ownership_source __vantage_ownership_source_dir
unset __vantage_ownership_dir __vantage_ownership_probe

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

# VANTAGE_INSTALLER_CLEANUP_BOOTSTRAP
__vantage_installer_dir="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
__vantage_cleanup_probe="$__vantage_installer_dir"
while [ "$__vantage_cleanup_probe" != "/" ]; do
    if [ -f "$__vantage_cleanup_probe/.installer_cleanup.sh" ]; then
        # shellcheck source=/dev/null
        . "$__vantage_cleanup_probe/.installer_cleanup.sh"
        break
    fi
    __vantage_cleanup_probe="$(dirname "$__vantage_cleanup_probe")"
done
unset __vantage_cleanup_probe

# EmailGrab installer and encrypted wrapper packager.
# Copyright (c) 2026-2036 Andrea Bodei <info at andreabodei.com>
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "${SCRIPT_DIR}/../../.installer_tool_versions.sh"
SCRIPTS_DIR="${SCRIPT_DIR}/scripts"
LOG_DIR="${SCRIPT_DIR}/logs"
if [[ -n "${VI_CONTEXT_FILE:-}" && -n "${VI_RUN_DIR:-}" && "${VI_COMPONENT_ID:-}" == info.emailgrab ]]; then
  LOG_DIR="${VI_RUN_DIR}/components/info.emailgrab/details"
fi
LOG_FILE="${LOG_DIR}/installer.log"
VENV_DIR=""
EMAILGRAB_DATA_DIR=""
INSTALL_USER=""
INSTALL_HOME=""
INSTALL_GROUP=""

INFRA_ARCHIVE_NAME="0109684768"
INFRA_LIB_DIR="/opt/infrascan/lib"
INFRA_ARCHIVE_PATH="${INFRA_LIB_DIR}/${INFRA_ARCHIVE_NAME}"
INFRA_ARCHIVE_MANIFEST_PATH="${INFRA_ARCHIVE_PATH}.manifest"
INFRA_EMAILGRAB_WRAPPER_SOURCE="${SCRIPTS_DIR}/emailgrab.wrapper"
INFRA_EMAILGRAB_BIN="/opt/infrascan/bin/emailgrab"
INFRA_EMAILGRAB_PUBLIC_BIN="/usr/bin/emailgrab"
INFRAUTH_PATH="/etc/infrascan/infrauth"

INSTALL_SYSTEM_DEPS=0
RUN_SMOKE_TESTS=1
STRICT_MODE=0
APT_UPDATED=0

declare -a INSTALLED=()
declare -a FAILED=()
declare -a WARNINGS=()
declare -a PHASE_RESULTS=()
PHASE_FAILURE_COUNT=0

usage() {
  cat <<EOF
Copyright (c) 2026-2036 Andrea Bodei - info at andreabodei.com

Usage: ./installer.sh [options]

Options:
  --system-deps       Install required apt packages.
  --skip-smoke-tests  Skip the wrapper smoke check (the dependency audit still runs).
  --strict            Return non-zero if warnings are emitted.
  --force             Reinstall every managed external package/tool.
  -h, --help          Show this help.
EOF
}

timestamp() {
  date '+%Y-%m-%d %H:%M:%S'
}

log() {
  mkdir -p "${LOG_DIR}" >/dev/null 2>&1 || true
  printf '[%s] %s\n' "$(timestamp)" "$*" | tee -a "${LOG_FILE}"
}

warn() {
  WARNINGS+=("$*")
  log "WARN: $*"
}

mark_installed() {
  INSTALLED+=("$1")
  log "OK: $1 installed"
}

mark_failed() {
  FAILED+=("$1: $2")
  log "FAIL: $1 - $2"
}

has_cmd() {
  command -v "$1" >/dev/null 2>&1
}

command_preview() {
  local text="$*"
  text="${text//$'\n'/ }"
  if ((${#text} > 220)); then
    printf '%s...' "${text:0:220}"
  else
    printf '%s' "${text}"
  fi
}

run_cmd() {
  installer_dependencies_ready || return $?
  local preview
  preview="$(command_preview "$@")"
  log "RUN: ${preview}"
  "$@" >>"${LOG_FILE}" 2>&1
}

valid_username() {
  [[ "$1" =~ ^[a-zA-Z_][a-zA-Z0-9._-]*$ ]]
}

# Owner of a path, portable across GNU and BSD stat.
path_owner() {
  stat -c '%U' "$1" 2>/dev/null || stat -f '%Su' "$1" 2>/dev/null || return 1
}

resolve_install_user() {
  vantage_runtime_resolve_identity || return
  INSTALL_USER="${VANTAGE_RUNTIME_USER}"
  INSTALL_HOME="${VANTAGE_RUNTIME_HOME}"
  INSTALL_GROUP="${VANTAGE_RUNTIME_GROUP}"
  EMAILGRAB_DATA_DIR="${INSTALL_HOME}/.local/share/vantage/emailgrab"
  VENV_DIR="${EMAILGRAB_DATA_DIR}/venv"
  if [[ "${VI_COMPONENT_ID:-}" == info.emailgrab && -n "${VI_RUN_DIR:-}" ]]; then
    LOG_DIR="${VI_RUN_DIR}/components/info.emailgrab/details"
  else
    LOG_DIR="${EMAILGRAB_DATA_DIR}/install-logs"
  fi
  LOG_FILE="${LOG_DIR}/installer.log"
}

run_as_install_user() {
  installer_dependencies_ready || return $?
  vantage_run_as_runtime_user "$@"
}

run_user_cmd() {
  local preview
  preview="$(command_preview "$@")"
  log "RUN(user:${INSTALL_USER}): ${preview}"
  run_as_install_user "$@" >>"${LOG_FILE}" 2>&1
}

run_privileged() {
  if [[ "${EUID}" -eq 0 ]]; then
    run_cmd "$@"
  elif has_cmd sudo; then
    run_cmd sudo "$@"
  else
    return 1
  fi
}

ensure_install_user_dir() {
  local path="$1"
  local component=""
  local current=""
  local relative=""
  local -a path_components=()
  [[ -n "${path}" ]] || return 1

  # Directories below the managed account's home are controlled by that
  # account.  Never repair them recursively as root: a planted symlink could
  # otherwise redirect chown into an unrelated system tree.  Validate every
  # existing component and let the managed account create its own directory.
  if [[ "${path}" == "${INSTALL_HOME}" || "${path}" == "${INSTALL_HOME}/"* ]]; then
    [[ "${INSTALL_HOME}" == /* && -d "${INSTALL_HOME}" && ! -L "${INSTALL_HOME}" ]] || {
      printf 'Unsafe managed home directory: %s\n' "${INSTALL_HOME}" >&2
      return 1
    }
    relative="${path#"${INSTALL_HOME}"}"
    relative="${relative#/}"
    current="${INSTALL_HOME}"
    if [[ -n "${relative}" ]]; then
      IFS='/' read -r -a path_components <<<"${relative}"
      for component in "${path_components[@]}"; do
        [[ -n "${component}" && "${component}" != "." && "${component}" != ".." ]] || {
          printf 'Unsafe managed directory path: %s\n' "${path}" >&2
          return 1
        }
        current="${current}/${component}"
        if [[ -L "${current}" || ( -e "${current}" && ! -d "${current}" ) ]]; then
          printf 'Refusing unsafe managed directory component: %s\n' "${current}" >&2
          return 1
        fi
      done
    fi
    if run_as_install_user mkdir -p -- "${path}" >/dev/null 2>&1 &&
       run_as_install_user test -w "${path}" >/dev/null 2>&1; then
      return 0
    fi
    printf 'Managed directory is not writable by %s: %s\n' \
      "${INSTALL_USER}" "${path}" >&2
    return 1
  fi

  # The reports directory is part of the root-owned staged source tree.  It is
  # the only location outside INSTALL_HOME that this helper may prepare.
  [[ "${path}" == "${SCRIPT_DIR}/reports" ]] || {
    printf 'Refusing managed directory outside approved roots: %s\n' "${path}" >&2
    return 1
  }
  if [[ -L "${path}" || ( -e "${path}" && ! -d "${path}" ) ]]; then
    printf 'Refusing unsafe reports directory: %s\n' "${path}" >&2
    return 1
  fi
  if run_as_install_user mkdir -p "${path}" >/dev/null 2>&1 && run_as_install_user test -w "${path}" >/dev/null 2>&1; then
    return 0
  fi
  run_privileged mkdir -p -- "${path}" || return 1
  [[ -d "${path}" && ! -L "${path}" ]] || return 1
  if [[ "${INSTALL_USER}" != "root" ]]; then
    run_privileged chown -h "${INSTALL_USER}:${INSTALL_GROUP}" "${path}" || return 1
  fi
  run_as_install_user test -w "${path}" >/dev/null 2>&1
}

apt_install_packages() {
  local reason="$1"
  shift
  local package
  local -a needed=()
  if [[ "$#" -eq 0 ]]; then
    return 0
  fi
  if ! has_cmd apt-get; then
    warn "${reason}: apt-get not available"
    return 1
  fi
  if [[ "${APT_UPDATED}" -ne 1 ]]; then
    run_privileged apt-get update || return 1
    APT_UPDATED=1
  fi
  for package in "$@"; do
    if installer_apt_package_current "$package"; then
      log "Skipping apt package ${package}: installed version is current or newer"
    else
      needed+=("$package")
    fi
  done
  [[ "${#needed[@]}" -gt 0 ]] || return 0
  run_privileged apt-get install -y "${needed[@]}"
}

ensure_system_deps() {
  if [[ "${INSTALL_SYSTEM_DEPS}" -ne 1 ]]; then
    return 0
  fi
  apt_install_packages "system dependencies" \
    curl git whois p7zip-full build-essential make gcc tar tor torsocks
}

ensure_dirs() {
  local managed_log=0 metadata="" owner="" links=""
  if [[ "${VI_COMPONENT_ID:-}" == info.emailgrab && -n "${VI_RUN_DIR:-}" ]]; then
    # Native stdout/stderr are redirected by the root adapter. aiuser never
    # needs write access to the protected evidence tree or this log leaf.
    (( EUID == 0 )) || return 77
    [[ "$LOG_DIR" == "$VI_RUN_DIR/components/info.emailgrab/details" &&
       -d "$VI_RUN_DIR" && ! -L "$VI_RUN_DIR" && ! -L "$LOG_DIR" ]] || return 77
    mkdir -p -- "$LOG_DIR" || return 73
    [[ "$(stat -c '%u' -- "$LOG_DIR")" == 0 ]] || return 77
    managed_log=1
  else
    ensure_install_user_dir "${LOG_DIR}" || return 1
  fi
  # Scan reports belong to the dispatcher spool. The runtime account need not
  # write to, or even traverse, the installer's source checkout.
  ensure_install_user_dir "$(dirname "${VENV_DIR}")" || return 1
  ensure_install_user_dir "${VENV_DIR}" || return 1
  if [[ -L "${LOG_FILE}" || ( -e "${LOG_FILE}" && ! -f "${LOG_FILE}" ) ]]; then
    printf 'Refusing unsafe EmailGrab log file: %s\n' "${LOG_FILE}" >&2
    return 1
  fi
  if (( managed_log )); then
    if [[ -e "$LOG_FILE" ]]; then
      metadata="$(stat -c '%u %h' -- "$LOG_FILE")" || return 73
      read -r owner links <<<"$metadata"
      [[ "$owner" == 0 && "$links" == 1 ]] || return 77
    fi
    : >>"$LOG_FILE" || return 73
    chmod 0600 -- "$LOG_FILE" || return 73
    return 0
  fi
  # LOG_DIR is owned by the managed account.  Create the leaf as that account;
  # privileged touch/chown here would follow a planted log-file symlink.
  run_as_install_user touch "${LOG_FILE}" >/dev/null 2>&1 || return 1
  run_as_install_user chmod 0600 "${LOG_FILE}" >/dev/null 2>&1 || return 1
}

install_python_deps() {
  local requirements="${SCRIPT_DIR}/data/requirements.txt"
  local -a pip_force=()
  installer_force_active && pip_force=(--force-reinstall)
  if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
    [[ -x /usr/bin/python3 ]] || {
      mark_failed "Python dependencies" \
        "suite Python runtime /usr/bin/python3 is unavailable"
      return 1
    }
    run_user_cmd /usr/bin/python3 -m venv "${VENV_DIR}" || return 1
  fi
  if ! run_user_cmd "${VENV_DIR}/bin/python" -m pip --version >/dev/null 2>&1; then
    run_user_cmd "${VENV_DIR}/bin/python" -m ensurepip --upgrade || true
  fi
  if installer_python_distribution_current "${VENV_DIR}/bin/python" pip; then
    log "Skipping pip: installed version is current or newer"
  else
    run_user_cmd "${VENV_DIR}/bin/python" -m pip install --upgrade \
      "${pip_force[@]}" pip || return 1
  fi
  if [[ -f "${requirements}" ]]; then
    if installer_python_requirements_current "${VENV_DIR}/bin/python" "${requirements}" &&
      [[ -x "${VENV_DIR}/bin/emailharvester" ]] &&
      run_user_cmd "${VENV_DIR}/bin/emailharvester" --help >/dev/null 2>&1; then
      log "Skipping Python requirements: every installed distribution is current and functional"
    else
      run_user_cmd "${VENV_DIR}/bin/python" -m pip install --upgrade \
        "${pip_force[@]}" \
        -r "${requirements}" || return 1
    fi
  fi
  mark_installed "Python dependencies (${VENV_DIR})"
}

ensure_infrauth_readable() {
  local target_dir link_count
  local runtime_group="${VANTAGE_RUNTIME_GROUP:-aiuser}"
  local runtime_user="${VANTAGE_RUNTIME_USER:-${VANTAGE_RUNTIME_ACCOUNT:-aiuser}}"
  target_dir="$(dirname "${INFRAUTH_PATH}")"
  getent group "${runtime_group}" >/dev/null 2>&1 || return 1
  [[ ! -L "${target_dir}" && ( ! -e "${target_dir}" || -d "${target_dir}" ) ]] || return 1
  [[ ! -L "${INFRAUTH_PATH}" && ( ! -e "${INFRAUTH_PATH}" || -f "${INFRAUTH_PATH}" ) ]] || return 1
  if [[ ! -e "${INFRAUTH_PATH}" ]]; then
    local tmp_auth
    tmp_auth="$(mktemp)"
    printf '%s\n' 'echo www.infrascan.net' >"${tmp_auth}"
    run_privileged install -d -m 755 "${target_dir}" || {
      rm -f "${tmp_auth}"
      return 1
    }
    run_privileged install -o root -g "${runtime_group}" -m 0640 \
      "${tmp_auth}" "${INFRAUTH_PATH}" || {
      rm -f "${tmp_auth}"
      return 1
    }
    rm -f "${tmp_auth}"
  fi
  link_count="$(stat -c '%h' -- "${INFRAUTH_PATH}" 2>/dev/null || true)"
  [[ "${link_count}" == 1 ]] || return 1
  run_privileged chmod 755 "${target_dir}" || return 1
  run_privileged chown "root:${runtime_group}" "${INFRAUTH_PATH}" || return 1
  run_privileged chmod 0640 "${INFRAUTH_PATH}" || return 1
  run_privileged /usr/sbin/runuser -u "${runtime_user}" -- \
    /usr/bin/test -r "${INFRAUTH_PATH}"
}

derive_archive_password() {
  local raw=""
  ensure_infrauth_readable >/dev/null || return 1
  raw="$(env -i PATH=/usr/bin:/bin bash --noprofile --norc "${INFRAUTH_PATH}" 2>/dev/null || true)"
  raw="$(printf '%s' "${raw}" | head -n 1 | tr -d '\r' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
  [[ -n "${raw}" ]] || return 1
  printf '%s' "${raw/www./info@}"
}

sha256_file() {
  if has_cmd sha256sum; then
    sha256sum "$1" | awk '{print $1}'
  elif has_cmd shasum; then
    shasum -a 256 "$1" | awk '{print $1}'
  elif has_cmd openssl; then
    openssl dgst -sha256 "$1" | awk '{print $NF}'
  else
    return 1
  fi
}

write_manifest() {
  local archive_path="$1"
  local manifest_path="$2"
  local tmp_manifest
  local archive_sha
  local rel_path
  local file_sha
  local manifest_source_dir="${3:-$SCRIPT_DIR}"
  local -a critical_paths=(
    "run_enumeration.sh"
    "installer.sh"
    "scripts/emailgrab.wrapper"
  )

  archive_sha="$(sha256_file "${archive_path}")" || return 1
  tmp_manifest="$(mktemp)"
  {
    printf 'manifest_version=1\n'
    printf 'archive_name=%s\n' "$(basename "${archive_path}")"
    printf 'archive_sha256=%s\n' "${archive_sha}"
    for rel_path in "${critical_paths[@]}"; do
      [[ -f "${manifest_source_dir}/${rel_path}" ]] || return 1
      file_sha="$(sha256_file "${manifest_source_dir}/${rel_path}")" || return 1
      printf 'critical_file %s %s\n' "${rel_path}" "${file_sha}"
    done
  } >"${tmp_manifest}"

  run_privileged install -o root -g aiuser -m 640 "${tmp_manifest}" "${manifest_path}" || {
    rm -f "${tmp_manifest}"
    return 1
  }
  rm -f "${tmp_manifest}"
}

verify_manifest() {
  local expected actual
  expected="$(awk -F= '$1=="archive_sha256"{print $2; exit}' "${INFRA_ARCHIVE_MANIFEST_PATH}")"
  [[ "${expected}" =~ ^[0-9a-fA-F]{64}$ ]] || return 1
  actual="$(sha256_file "${INFRA_ARCHIVE_PATH}")" || return 1
  [[ "${actual}" == "${expected}" ]]
}

download_file() {
  local url="$1"
  local dest="$2"
  if has_cmd curl; then
    curl -fL --progress-bar "${url}" -o "${dest}"
  elif has_cmd wget; then
    wget --progress=bar:force:noscroll -O "${dest}" "${url}"
  else
    return 1
  fi
}

resolve_shc_cmd() {
  if has_cmd shc; then
    command -v shc
  elif [[ -x /usr/local/bin/shc ]]; then
    printf '%s\n' /usr/local/bin/shc
  else
    return 1
  fi
}

shc_package_available() {
  has_cmd apt-cache || return 1
  local candidate
  candidate="$(apt-cache policy shc 2>/dev/null | awk '/Candidate:/ && !seen {print $2; seen=1}')"
  [[ -n "${candidate}" && "${candidate}" != "(none)" ]]
}

install_shc_from_source() {
  local shc_tag="${SHC_VERSION:-}"
  local build_dir archive_path src_dir jobs=1
  local url

  [[ -n "${shc_tag}" ]] ||
    shc_tag="$(installer_github_latest_tag neurobin/shc 2>/dev/null || printf '%s' 4.0.3)"
  url="https://github.com/neurobin/shc/archive/refs/tags/${shc_tag}.tar.gz"

  apt_install_packages "shc build dependencies" make gcc tar curl autoconf automake >/dev/null 2>&1 || true
  has_cmd make && { has_cmd cc || has_cmd gcc; } && has_cmd tar || return 1

  build_dir="$(mktemp -d "${TMPDIR:-/tmp}/shc_build_XXXXXX")"
  archive_path="${build_dir}/shc.tar.gz"
  if ! download_file "${url}" "${archive_path}"; then
    url="https://github.com/neurobin/shc/archive/refs/tags/v${shc_tag#v}.tar.gz"
    download_file "${url}" "${archive_path}" || {
      rm -rf "${build_dir}"
      return 1
    }
  fi
  tar -xf "${archive_path}" -C "${build_dir}" || {
    rm -rf "${build_dir}"
    return 1
  }
  src_dir="$(find "${build_dir}" -mindepth 1 -maxdepth 1 -type d -name 'shc-*' | head -n 1)"
  [[ -n "${src_dir}" ]] || {
    rm -rf "${build_dir}"
    return 1
  }
  if [[ ! -x "${src_dir}/configure" && -x "${src_dir}/autogen.sh" ]]; then
    (cd "${src_dir}" && ./autogen.sh)
  fi
  [[ -x "${src_dir}/configure" ]] || {
    rm -rf "${build_dir}"
    return 1
  }
  has_cmd nproc && jobs="$(nproc)"
  (cd "${src_dir}" && ./configure) || {
    rm -rf "${build_dir}"
    return 1
  }
  make -C "${src_dir}" -j"${jobs}" || {
    rm -rf "${build_dir}"
    return 1
  }
  run_privileged make -C "${src_dir}" install || {
    rm -rf "${build_dir}"
    return 1
  }
  rm -rf "${build_dir}"
}

installer_shared_shc_change() {
    local requested="$1" binary=""
    # Distribution prerequisites remain current-aware; --force rebuilds the
    # managed upstream compiler without forcing unrelated package scripts.
    if ! installer_force_active && shc_package_available; then
        apt_install_packages "shc compiler" shc >/dev/null 2>&1 || true
        binary="$(resolve_shc_cmd 2>/dev/null || true)"
        vi_shc_inspect "$binary" || return $?
        if [[ "$VI_DEP_HEALTH" == passed ]] &&
           installer_version_ge_unforced "$VI_DEP_INSTALLED" "$requested"; then
            return 0
        fi
    fi
    local SHC_VERSION="$requested"
    install_shc_from_source || return 1
}

ensure_shc_present() {
    local force=0
    installer_force_active && force=1
    installer_load_shared_shc || return $?
    vi_shc_ensure resolve_shc_cmd installer_shc_target \
        installer_version_ge_unforced installer_shared_shc_change "$force" 4.0.3 \
        "github-release:${SHC_VERSION:-latest}"
}

patch_emailgrab_runtime_compat() {
  /usr/bin/python3 - "$1" <<'PY_EMAILGRAB_CALLER_REPORTS'
from pathlib import Path
import os
import sys

path = Path(sys.argv[1])
if not path.is_file() or path.is_symlink():
    raise SystemExit('Unsafe EmailGrab runtime source')
source = path.read_text()
start = source.index('load_local_portscan_reports() {')
end = source.index('\n}\n', start) + 3
block = source[start:end]
if 'local search_dir="${2:-$INVOCATION_DIR}"' not in block:
    anchor = '    local report\n'
    if block.count(anchor) != 1:
        raise SystemExit('Unrecognized local report loader')
    block = block.replace(anchor, anchor + '    local search_dir="${2:-$INVOCATION_DIR}"\n', 1)
    block = block.replace('[ -d "$INVOCATION_DIR" ]', '[ -d "$search_dir" ]')
    block = block.replace('find "$INVOCATION_DIR" -maxdepth 1 -type f',
                          'find -P "$search_dir" -maxdepth 1 -type f -readable')
    source = source[:start] + block + source[end:]
marker = '    # VANTAGE_EMAILGRAB_TRUSTED_CALLER_REPORTS\n'
if marker not in source:
    anchor = '    if [ -n "$PORTSCAN_BIN" ] && [ -x "$PORTSCAN_BIN" ]; then\n'
    if source.count(anchor) != 1:
        raise SystemExit('Unrecognized EmailGrab private discovery boundary')
    caller = '''    # VANTAGE_EMAILGRAB_TRUSTED_CALLER_REPORTS
    # Private same-target reports above remain authoritative, including an
    # explicitly empty scan. Only fall back to readable caller evidence after
    # the dispatcher has established the fixed runtime identity.
    if [[ "${VANTAGE_DISPATCHED:-0}" == 1 &&
          "$(/usr/bin/id -u)" == "$(/usr/bin/id -u aiuser)" &&
          -n "${VANTAGE_CALLER_CWD:-}" &&
          "$VANTAGE_CALLER_CWD" != "$INVOCATION_DIR" ]]; then
        if [[ -d "$VANTAGE_CALLER_CWD" && ! -L "$VANTAGE_CALLER_CWD" &&
              -r "$VANTAGE_CALLER_CWD" && -x "$VANTAGE_CALLER_CWD" ]]; then
            load_local_portscan_reports reports "$VANTAGE_CALLER_CWD"
            if [ "${#reports[@]}" -gt 0 ] &&
               parse_web_scan_reports "$domain" "$output_file" "$parse_log" "${reports[@]}"; then
                print_status "Using an existing same-target portscan report from readable caller directory $VANTAGE_CALLER_CWD"
                return 0
            fi
        else
            print_status 'Caller report directory is not readable/searchable; performing fresh port discovery'
        fi
    fi

'''
    source = source.replace(anchor, caller + anchor, 1)
temporary = path.with_name(path.name + '.vantage-new')
temporary.write_text(source)
os.chmod(temporary, path.stat().st_mode & 0o777)
os.replace(temporary, path)
PY_EMAILGRAB_CALLER_REPORTS
}

patch_emailgrab_http_scheme_compat() {
  /usr/bin/python3 - "$1" <<'PY_EMAILGRAB_HTTP_SCHEME'
from pathlib import Path
import ast
import os
import sys

path = Path(sys.argv[1])
if not path.is_file() or path.is_symlink():
    raise SystemExit('Unsafe EmailGrab HTTP discovery source')
source = path.read_text()
marker = '        # VANTAGE_EMAILGRAB_REJECT_CLEARTEXT_TLS_DIAGNOSTIC\n'
if marker not in source:
    anchor = '        response = connection.getresponse()\n'
    if source.count(anchor) != 1:
        raise SystemExit('Unrecognized EmailGrab HTTP response boundary')
    compatibility = '''        # VANTAGE_EMAILGRAB_REJECT_CLEARTEXT_TLS_DIAGNOSTIC
        # TLS listeners can explain a wrong-scheme request using HTTP 400.
        # Such a diagnostic is not a second HTTP application to crawl. Keep
        # ordinary errors and authentication responses as valid web hits.
        if parsed.scheme == "http" and response.status == 400:
            try:
                diagnostic = response.read(4096).lower()
            except (OSError, http.client.HTTPException):
                diagnostic = b""
            if any(message in diagnostic for message in (
                b"speaking plain http to an ssl-enabled server port",
                b"plain http request was sent to https port",
            )):
                return False
'''
    source = source.replace(anchor, anchor + compatibility, 1)
ast.parse(source)
temporary = path.with_name(path.name + '.vantage-new')
temporary.write_text(source)
os.chmod(temporary, path.stat().st_mode & 0o777)
os.replace(temporary, path)
PY_EMAILGRAB_HTTP_SCHEME
}

patch_emailgrab_log_lifecycle_compat() {
  /usr/bin/python3 - "$1" <<'PY_EMAILGRAB_LOG_LIFECYCLE'
from pathlib import Path
import os
import sys

path = Path(sys.argv[1])
if not path.is_file() or path.is_symlink():
    raise SystemExit('Unsafe EmailGrab log runtime source')
source = path.read_text()
marker = '# VANTAGE_EMAILGRAB_JOIN_RUNTIME_LOGGERS\n'
if marker not in source:
    old = 'EMAILGRAB_LOG_INITIALIZED=false\n'
    if source.count(old) != 1:
        raise SystemExit('Unrecognized EmailGrab log state')
    source = source.replace(old, old + '''# VANTAGE_EMAILGRAB_JOIN_RUNTIME_LOGGERS
EMAILGRAB_SAVED_STDOUT=""
EMAILGRAB_SAVED_STDERR=""
EMAILGRAB_STDOUT_TEE_PID=""
EMAILGRAB_STDERR_TEE_PID=""
''', 1)
    old = '''        exec > >(tee -a -- "$EMAILGRAB_LOG_FILE") \\
            2> >(tee -a -- "$EMAILGRAB_LOG_FILE" >&2)'''
    new = '''        exec {EMAILGRAB_SAVED_STDOUT}>&1 {EMAILGRAB_SAVED_STDERR}>&2 || return 1
        exec > >(exec tee -a -- "$EMAILGRAB_LOG_FILE" 2>&"$EMAILGRAB_SAVED_STDERR")
        EMAILGRAB_STDOUT_TEE_PID=$!
        exec 2> >(exec tee -a -- "$EMAILGRAB_LOG_FILE" >&"$EMAILGRAB_SAVED_STDERR")
        EMAILGRAB_STDERR_TEE_PID=$!'''
    if source.count(old) != 1:
        raise SystemExit('Unrecognized EmailGrab tee initialization')
    source = source.replace(old, new, 1)
    old = '''cleanup() {
    if [ -n "$WEB_ENDPOINT_PID" ]; then
        kill -TERM "$WEB_ENDPOINT_PID" 2>/dev/null || true
        wait "$WEB_ENDPOINT_PID" 2>/dev/null || true
        WEB_ENDPOINT_PID=""
    fi
    if [ -d "$TEMP_DIR" ]; then
        rm -rf "$TEMP_DIR"
    fi
}'''
    new = '''finish_runtime_log() {
    local log_status=0 child_status pid
    # Restoring both streams closes every parent pipe writer before waiting.
    if [ -n "$EMAILGRAB_SAVED_STDOUT" ]; then
        exec 1>&"$EMAILGRAB_SAVED_STDOUT"
        exec {EMAILGRAB_SAVED_STDOUT}>&-
        EMAILGRAB_SAVED_STDOUT=""
    fi
    if [ -n "$EMAILGRAB_SAVED_STDERR" ]; then
        exec 2>&"$EMAILGRAB_SAVED_STDERR"
        exec {EMAILGRAB_SAVED_STDERR}>&-
        EMAILGRAB_SAVED_STDERR=""
    fi
    for pid in "$EMAILGRAB_STDOUT_TEE_PID" "$EMAILGRAB_STDERR_TEE_PID"; do
        [ -n "$pid" ] || continue
        if wait "$pid"; then
            :
        else
            child_status=$?
            printf 'emailgrab: runtime log writer failed (exit %s)\\n' "$child_status" >&2
            [ "$log_status" -ne 0 ] || log_status="$child_status"
        fi
    done
    EMAILGRAB_STDOUT_TEE_PID=""
    EMAILGRAB_STDERR_TEE_PID=""
    return "$log_status"
}

cleanup() {
    local cleanup_status=$? log_status=0
    trap - EXIT
    if [ -n "$WEB_ENDPOINT_PID" ]; then
        kill -TERM "$WEB_ENDPOINT_PID" 2>/dev/null || true
        wait "$WEB_ENDPOINT_PID" 2>/dev/null || true
        WEB_ENDPOINT_PID=""
    fi
    if [ -d "$TEMP_DIR" ]; then
        rm -rf "$TEMP_DIR"
    fi
    finish_runtime_log || log_status=$?
    if [ "$cleanup_status" -eq 0 ] && [ "$log_status" -ne 0 ]; then
        cleanup_status="$log_status"
    fi
    exit "$cleanup_status"
}'''
    if source.count(old) != 1:
        raise SystemExit('Unrecognized EmailGrab cleanup boundary')
    source = source.replace(old, new, 1)
temporary = path.with_name(path.name + '.vantage-new')
temporary.write_text(source)
os.chmod(temporary, path.stat().st_mode & 0o777)
os.replace(temporary, path)
PY_EMAILGRAB_LOG_LIFECYCLE
}

bundle_emailgrab_archive() {
  local parent_dir source_name tmp_dir archive_tmp archive_log archive_password payload_root phase_support
  parent_dir="$(dirname "${SCRIPT_DIR}")"
  source_name="$(basename "${SCRIPT_DIR}")"
  tmp_dir="$(mktemp -d)"
  archive_tmp="${tmp_dir}/${INFRA_ARCHIVE_NAME}"
  archive_log="${tmp_dir}/7z.log"

  mkdir -p "${tmp_dir}/payload" || { rm -rf "${tmp_dir}"; return 1; }
  cp -a "${SCRIPT_DIR}" "${tmp_dir}/payload/${source_name}" || {
    rm -rf "${tmp_dir}"
    return 1
  }
  parent_dir="${tmp_dir}/payload"
  payload_root="${parent_dir}/${source_name}"
  phase_support="${SCRIPT_DIR}/../../../orchestra/suite-installer/lib/native_phases.sh"
  if [[ ! -f "$phase_support" || -L "$phase_support" ]] ||
     ! install -m 0644 "$phase_support" "${payload_root}/scripts/.installer_native_phases.sh"; then
    rm -rf "${tmp_dir}"
    return 69
  fi
  patch_emailgrab_runtime_compat "${payload_root}/run_enumeration.sh" || {
    rm -rf "${tmp_dir}"
    return 1
  }
  patch_emailgrab_http_scheme_compat "${payload_root}/scripts/web_service_discovery.py" || {
    rm -rf "${tmp_dir}"
    return 1
  }
  patch_emailgrab_log_lifecycle_compat "${payload_root}/run_enumeration.sh" || {
    rm -rf "${tmp_dir}"
    return 1
  }
  bash -n "${payload_root}/run_enumeration.sh" || {
    rm -rf "${tmp_dir}"
    return 1
  }

  [[ -f "${SCRIPT_DIR}/run_enumeration.sh" ]] || {
    mark_failed "EmailGrab encrypted bundle" "run_enumeration.sh not found"
    rm -rf "${tmp_dir}"
    return 1
  }
  [[ -f "${INFRA_EMAILGRAB_WRAPPER_SOURCE}" ]] || {
    mark_failed "EmailGrab encrypted bundle" "wrapper not found: ${INFRA_EMAILGRAB_WRAPPER_SOURCE}"
    rm -rf "${tmp_dir}"
    return 1
  }

  has_cmd 7z || apt_install_packages "encrypted archive tool" p7zip-full || return 1
  archive_password="$(derive_archive_password || true)"
  [[ -n "${archive_password}" ]] || {
    rm -rf "${tmp_dir}"
    mark_failed "EmailGrab encrypted bundle" "unable to derive archive password"
    return 1
  }

  log "Creating encrypted EmailGrab bundle: ${INFRA_ARCHIVE_PATH}"
  if ! (cd "${parent_dir}" && 7z a -t7z -m0=lzma2 -mx=3 -md=16m -mmt=1 -mhe=on -bso0 -bsp0 -bse0 "-p${archive_password}" "${archive_tmp}" "${source_name}" \
      "-xr!.git" "-xr!.venv" "-xr!.venvs" "-xr!venv" "-xr!__pycache__" "-xr!*.pyc" "-xr!*.pyo" \
      "-xr!.pytest_cache" "-xr!.ruff_cache" "-xr!.mypy_cache" "-xr!*.egg-info" "-xr!*.log" "-xr!*.orig" "-xr!*.rej" \
      "-xr!.cache" "-xr!.tox" "-xr!.nox" "-xr!.hypothesis" "-xr!.benchmarks" "-xr!htmlcov" "-xr!.coverage*" "-xr!coverage.xml" \
      "-xr!*.wrapper.x" "-xr!*.wrapper.x.c" "-xr!build" "-xr!dist" "-xr!logs" "-xr!reports" "-xr!node_modules" \
      "-xr!.claude" "-xr!.cursor" "-xr!.idea" "-xr!.vscode" "-xr!*conflicted copy*" "-xr!*~" "-xr!*.bak" \
      "-xr!*.backup" "-xr!*.swp" "-xr!*.swo" "-xr!*.tmp" "-xr!*.temp" "-xr!.DS_Store" "-xr!Thumbs.db" \
      "-xr!${source_name}/tests" "-xr!${source_name}/memory" "-xr!${source_name}/previous-opensource" \
      "-xr!${source_name}/example.invalid.emails.txt" "-xr!${source_name}/data/final_test.json" \
      "-xr!${source_name}/data/httpbin_emails.csv" "-xr!${source_name}/data/httpbin_test.csv" \
      "-xr!${source_name}/data/ietf_emails.txt" "-xr!${source_name}/data/ietf_test.json" \
      "-xr!${source_name}/data/whois_emails.txt" "-xr!${source_name}/data/whois_test.csv" \
      "-xr!${source_name}/logs/*" \
      "-xr!${source_name}/reports/*" >/dev/null 2>"${archive_log}"); then
    [[ -s "${archive_log}" ]] && sed -n '1,12p' "${archive_log}" >&2
    unset archive_password
    rm -rf "${tmp_dir}"
    mark_failed "EmailGrab encrypted bundle" "7z archive creation failed"
    return 1
  fi
  if [[ -f "${archive_tmp}.7z" && ! -f "${archive_tmp}" ]]; then
    mv -f "${archive_tmp}.7z" "${archive_tmp}"
  fi
  if ! 7z t "-p${archive_password}" "${archive_tmp}" >/dev/null 2>>"${archive_log}"; then
    [[ -s "${archive_log}" ]] && sed -n '1,12p' "${archive_log}" >&2
    unset archive_password
    rm -rf "${tmp_dir}"
    mark_failed "EmailGrab encrypted bundle" "encrypted archive self-test failed"
    return 1
  fi
  unset archive_password

  run_privileged install -d -m 755 "${INFRA_LIB_DIR}" || {
    rm -rf "${tmp_dir}"
    return 1
  }
  run_privileged install -o root -g aiuser -m 640 "${archive_tmp}" "${INFRA_ARCHIVE_PATH}" || {
    rm -rf "${tmp_dir}"
    return 1
  }
  write_manifest "${INFRA_ARCHIVE_PATH}" "${INFRA_ARCHIVE_MANIFEST_PATH}" "${payload_root}" || {
    rm -rf "${tmp_dir}"
    mark_failed "EmailGrab encrypted bundle" "manifest creation failed"
    return 1
  }
  rm -rf "${tmp_dir}"
  verify_manifest || {
    mark_failed "EmailGrab encrypted bundle" "manifest verification failed"
    return 1
  }
  mark_installed "EmailGrab encrypted bundle (${INFRA_ARCHIVE_PATH})"
}

compile_emailgrab_wrapper() {
  local shc_cmd tmp_dir tmp_source tmp_bin fingerprint
  [[ -f "${INFRA_EMAILGRAB_WRAPPER_SOURCE}" ]] || {
    mark_failed "emailgrab wrapper" "wrapper not found: ${INFRA_EMAILGRAB_WRAPPER_SOURCE}"
    return 1
  }
  ensure_shc_present || {
    mark_failed "emailgrab wrapper" "shc is unavailable"
    return 1
  }
  shc_cmd="$(resolve_shc_cmd)"
  fingerprint="$(vi_shc_build_fingerprint "$shc_cmd" emailgrab-normalized-shebang-relaxed-v1 \
    "$INFRA_EMAILGRAB_WRAPPER_SOURCE")" || return $?
  if ! installer_force_active && vi_shc_worker_matches "$INFRA_EMAILGRAB_BIN" "$fingerprint" &&
     verify_manifest && run_as_install_user /usr/bin/env VANTAGE_DISPATCHED=1 timeout 30 \
       "$INFRA_EMAILGRAB_BIN" --help >/dev/null 2>&1; then
    run_privileged test -x /usr/bin/infra-scan-main || return 1
    run_privileged ln -sfn /usr/bin/infra-scan-main "$INFRA_EMAILGRAB_PUBLIC_BIN" || return 1
    mark_installed "Reusing verified emailgrab worker ($INFRA_EMAILGRAB_BIN)"
    return 0
  fi
  tmp_dir="$(mktemp -d /var/tmp/emailgrab-compile.XXXXXX)" || return 73
  tmp_source="${tmp_dir}/emailgrab.wrapper"
  tmp_bin="${tmp_dir}/emailgrab"
  sed '1 s|^#!.*$|#!/bin/bash|' "${INFRA_EMAILGRAB_WRAPPER_SOURCE}" >"${tmp_source}"
  chmod 700 "${tmp_source}"
  log "Compiling ${INFRA_EMAILGRAB_WRAPPER_SOURCE} with shc into ${INFRA_EMAILGRAB_BIN}"
  "${shc_cmd}" -r -f "${tmp_source}" -o "${tmp_bin}" >/dev/null 2>&1 || {
    rm -rf "${tmp_dir}"
    mark_failed "emailgrab wrapper" "shc compilation failed"
    return 1
  }
  chmod 0711 "$tmp_dir" && chmod 0755 "$tmp_bin" || { rm -rf "$tmp_dir"; return 1; }
  run_as_install_user /usr/bin/env VANTAGE_DISPATCHED=1 timeout 30 "$tmp_bin" --help \
    >"$tmp_dir/health.log" 2>&1 || {
    sed -n '1,12p' "$tmp_dir/health.log" >&2
    rm -rf "$tmp_dir"
    mark_failed 'emailgrab worker' 'candidate startup check failed; existing worker retained'
    return 1
  }
  run_privileged install -d -o root -g aiuser -m 750 /opt/infrascan/bin || { rm -rf "$tmp_dir"; return 1; }
  run_privileged install -o root -g aiuser -m 750 "${tmp_bin}" "${INFRA_EMAILGRAB_BIN}" || {
    rm -rf "${tmp_dir}"
    return 1
  }
  vi_shc_worker_stamp "$INFRA_EMAILGRAB_BIN" "$fingerprint" >"$tmp_dir/worker.fingerprint" || { rm -rf "$tmp_dir"; return 1; }
  run_privileged install -o root -g aiuser -m 640 "$tmp_dir/worker.fingerprint" \
    "${INFRA_EMAILGRAB_BIN}.fingerprint" || { rm -rf "$tmp_dir"; return 1; }
  run_privileged test -x /usr/bin/infra-scan-main || {
    rm -rf "${tmp_dir}"
    mark_failed "emailgrab wrapper" "VANTAGE runtime frontend is not installed"
    return 1
  }
  run_privileged ln -sfn /usr/bin/infra-scan-main "${INFRA_EMAILGRAB_PUBLIC_BIN}" || { rm -rf "$tmp_dir"; return 1; }
  rm -rf "${tmp_dir}"
  mark_installed "emailgrab wrapper (${INFRA_EMAILGRAB_BIN})"
}

verify_install() {
  local failed=0

  if [[ ! -f "${INFRA_ARCHIVE_PATH}" ]]; then
    mark_failed "Post-install verification" "encrypted archive is missing: ${INFRA_ARCHIVE_PATH}"
    failed=1
  fi
  if [[ ! -f "${INFRA_ARCHIVE_MANIFEST_PATH}" ]]; then
    mark_failed "Post-install verification" "archive manifest is missing: ${INFRA_ARCHIVE_MANIFEST_PATH}"
    failed=1
  fi
  if [[ ! -x "${INFRA_EMAILGRAB_BIN}" ]]; then
    mark_failed "Post-install verification" "emailgrab wrapper is missing or not executable: ${INFRA_EMAILGRAB_BIN}"
    failed=1
  fi

  if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
    mark_failed "EmailGrab dependency audit" "Python is missing from ${VENV_DIR}"
    failed=1
  elif installer_python_requirements_consistent \
    "${VENV_DIR}/bin/python" "${SCRIPT_DIR}/data/requirements.txt"; then
    mark_installed "EmailGrab scoped dependency audit"
  else
    mark_failed "EmailGrab dependency audit" \
      "owned dependency closure is inconsistent in ${VENV_DIR}"
    failed=1
  fi

  if [[ ! -x "${VENV_DIR}/bin/emailharvester" ]]; then
    mark_failed "EmailHarvester dependency audit" "console command is missing from ${VENV_DIR}/bin"
    failed=1
  elif run_user_cmd "${VENV_DIR}/bin/emailharvester" --help; then
    mark_installed "EmailHarvester console command"
  else
    mark_failed "EmailHarvester dependency audit" "console command failed its --help check"
    failed=1
  fi

  if [[ "${RUN_SMOKE_TESTS}" -eq 1 ]]; then
    if [[ -x "${INFRA_EMAILGRAB_BIN}" ]] && "${INFRA_EMAILGRAB_BIN}" --help >/dev/null 2>&1; then
      mark_installed "emailgrab wrapper smoke test"
    else
      mark_failed "emailgrab wrapper smoke test" "--help invocation failed"
      failed=1
    fi
  fi
  return "${failed}"
}

run_phase() {
  local name="$1"
  shift
  local start end elapsed rc phase operation
  case "$name" in
    Preflight) phase=preflight; operation=identity ;;
    Dependencies) phase=dependencies; operation=providers ;;
    'Encrypted Bundle and emailgrab Wrapper') phase=build; operation=release ;;
    'Post-Install Verification') phase=verify; operation=release ;;
    *) return 64 ;;
  esac
  vi_native_phase_begin "$phase" "$operation" || return $?
  log "==================== PHASE START: ${name} ===================="
  start="$(date +%s)"
  set +e
  "$@"
  rc=$?
  set -e
  end="$(date +%s)"
  elapsed=$((end - start))
  if [[ "${rc}" -eq 0 ]]; then
    vi_native_phase_end || return $?
    PHASE_RESULTS+=("${name}: ok (${elapsed}s)")
    log "==================== PHASE OK: ${name} (${elapsed}s) ===================="
  else
    vi_native_phase_fail "$rc" "Required EmailGrab phase failed: $name" || true
    PHASE_FAILURE_COUNT=$((PHASE_FAILURE_COUNT + 1))
    PHASE_RESULTS+=("${name}: fail (rc=${rc}, ${elapsed}s)")
    log "==================== PHASE FAIL: ${name} (rc=${rc}, ${elapsed}s) ===================="
  fi
  return "${rc}"
}

phase_preflight() {
  resolve_install_user || return
  ensure_dirs || return
  log "Installing user-level dependencies as: ${INSTALL_USER}"
  if [[ "${EUID}" -eq 0 && "${INSTALL_USER}" != "root" ]]; then
    log "Detected root execution; pip/gem steps will run as ${INSTALL_USER}."
  fi
}

phase_tools() {
  local failed=0
  ensure_system_deps || return 1
  install_python_deps || {
    mark_failed "Python dependencies" "installation failed"
    failed=1
  }
  return "${failed}"
}

phase_package() {
  # The worker must never be compiled/published against a failed or stale
  # payload. A packaging failure is a hard prerequisite failure.
  bundle_emailgrab_archive || return $?
  compile_emailgrab_wrapper
}

print_summary() {
  log "==================== INSTALL SUMMARY ===================="
  log "Install user: ${INSTALL_USER} (${INSTALL_HOME})"
  log "EmailGrab data root: ${EMAILGRAB_DATA_DIR}"
  log "Python venv: ${VENV_DIR}"
  log "Encrypted archive: ${INFRA_ARCHIVE_PATH}"
  log "Archive manifest: ${INFRA_ARCHIVE_MANIFEST_PATH}"
  log "System wrapper: ${INFRA_EMAILGRAB_BIN}"
  log "Installed items: ${#INSTALLED[@]}"
  for item in "${INSTALLED[@]}"; do
    log "  - ${item}"
  done
  log "Failed items: ${#FAILED[@]}"
  for item in "${FAILED[@]}"; do
    log "  - ${item}"
  done
  log "Warnings: ${#WARNINGS[@]}"
  for item in "${WARNINGS[@]}"; do
    log "  - ${item}"
  done
  log "Phase results: ${#PHASE_RESULTS[@]}"
  for item in "${PHASE_RESULTS[@]}"; do
    log "  - ${item}"
  done
  log "Failed phases: ${PHASE_FAILURE_COUNT}"
}

main() {
  while [[ "$#" -gt 0 ]]; do
    case "$1" in
      --system-deps) INSTALL_SYSTEM_DEPS=1 ;;
      --skip-smoke-tests) RUN_SMOKE_TESTS=0 ;;
      --strict) STRICT_MODE=1 ;;
      --force)
        export VANTAGE_INSTALLER_FORCE=1
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        echo "Unknown option: $1" >&2
        usage >&2
        exit 1
        ;;
    esac
    shift
  done

  vi_native_phase_begin preflight bootstrap
  vantage_info_ensure_runtime_account || {
    echo "Unable to prepare and validate the fixed aiuser runtime account." >&2
    exit 1
  }

  if ! declare -F vantage_register_installer_cleanup >/dev/null 2>&1 ||
    ! vantage_register_installer_cleanup "${SCRIPT_DIR}"; then
    echo "Unable to register scoped post-install cleanup." >&2
    exit 1
  fi

  mkdir -p "${LOG_DIR}" 2>/dev/null || true
  : >"${LOG_FILE}" 2>/dev/null || true
  vi_native_phase_end
  run_phase "Preflight" phase_preflight || {
    print_summary
    exit 1
  }
  run_phase "Dependencies" phase_tools || {
    log 'BLOCKED: packaging requires successful dependency preparation'
    print_summary
    exit 1
  }
  run_phase "Encrypted Bundle and emailgrab Wrapper" phase_package || {
    log 'BLOCKED: final verification requires successful packaging'
    print_summary
    exit 1
  }
  run_phase "Post-Install Verification" verify_install || true
  print_summary

  if [[ "${#FAILED[@]}" -gt 0 || "${PHASE_FAILURE_COUNT}" -gt 0 ]]; then
    exit 1
  fi
  if [[ "${STRICT_MODE}" -eq 1 && "${#WARNINGS[@]}" -gt 0 ]]; then
    exit 1
  fi
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
