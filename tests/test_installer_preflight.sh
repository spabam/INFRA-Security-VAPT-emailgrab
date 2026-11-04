#!/usr/bin/env bash
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
# shellcheck disable=SC2317 # Fixtures are invoked indirectly by sourced functions.
set -euo pipefail

TEST_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# Source helpers without running the installer.
# shellcheck source=/dev/null
source "$TEST_DIR/../installer.sh"
TEST_TMP="$(mktemp -d /var/tmp/emailgrab-preflight-test.XXXXXX)"
trap 'rm -rf -- "$TEST_TMP"' EXIT

fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }

# Conditional invocation disables errexit inside the phase, matching run_phase.
(
  resolve_install_user() { return 42; }
  ensure_dirs() { fail 'directories were prepared after identity resolution failed'; }
  log() { fail 'preflight reported success after identity resolution failed'; }
  if phase_preflight; then
    fail 'preflight accepted failed identity resolution'
  else
    [[ "$?" == 42 ]] || fail 'preflight lost the identity failure status'
  fi
)

(
  resolve_install_user() { return 0; }
  ensure_dirs() { return 43; }
  log() { fail 'preflight reported success after directory preparation failed'; }
  if phase_preflight; then
    fail 'preflight accepted failed directory preparation'
  else
    [[ "$?" == 43 ]] || fail 'preflight lost the directory failure status'
  fi
)

(
  INSTALL_HOME="$TEST_TMP/home"
  LOG_DIR="$INSTALL_HOME/.local/share/vantage/emailgrab/install-logs"
  LOG_FILE="$LOG_DIR/installer.log"
  VENV_DIR="$INSTALL_HOME/.local/share/vantage/emailgrab/venv"
  SCRIPT_DIR="$TEST_TMP/inaccessible-checkout"
  mkdir -p "$INSTALL_HOME"
  # Any attempt to prepare reports in the source tree fails this fixture.
  ensure_install_user_dir() {
    [[ "$1" == "$INSTALL_HOME"/* ]] ||
      fail "preflight tried to write outside the runtime home: $1"
    mkdir -p -- "$1"
  }
  run_as_install_user() { "$@"; }
  ensure_dirs || fail 'managed directories could not be prepared without checkout access'
  [[ -f "$LOG_FILE" && -d "$VENV_DIR" ]] || fail 'managed directories are incomplete'
  [[ "$(stat -c '%a' "$LOG_FILE")" == 600 ]] || fail 'installer log is not private'
  [[ ! -e "$SCRIPT_DIR" ]] || fail 'preflight created source-tree reports'
)

printf 'EmailGrab preflight failure propagation and checkout independence checks passed.\n'
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
