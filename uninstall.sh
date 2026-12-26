#!/usr/bin/env bash
set -euo pipefail
# Share the exact path and content checks with the installer.
source "$(dirname -- "${BASH_SOURCE[0]}")/install.sh" "$@"
