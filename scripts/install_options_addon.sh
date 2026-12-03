#!/usr/bin/env sh
# [Unusual Whales fork] Install the optional Optopsy options-backtest add-on.
#
# Optopsy (https://github.com/goldspanlabs/optopsy) is AGPL-3.0 and is NOT part
# of this MIT project: it is never vendored, only installed on request. It
# powers the `options_backtest` tool; without it that tool returns these steps.
#
# Optopsy needs Python 3.12 or 3.13. It caps rich<15 only for its own data CLI,
# which we do not use, so it is installed with --no-deps to keep the app's
# hash-locked rich 15; its two real runtime deps are installed explicitly.
#
# Usage: scripts/install_options_addon.sh [python]   (default: python)
set -eu

PY="${1:-python}"
OPTOPSY_VERSION="${OPTOPSY_VERSION:-2.4.2}"

"$PY" - <<'EOF'
import sys
if not ((3, 12) <= sys.version_info[:2] < (3, 14)):
    sys.exit(f"Optopsy needs Python 3.12 or 3.13; this is {sys.version.split()[0]}")
EOF

"$PY" -m pip install --no-cache-dir --no-deps "optopsy==${OPTOPSY_VERSION}"
"$PY" -m pip install --no-cache-dir "empyrical-reloaded==0.7.3" "pandas-ta-classic==0.3.78"
"$PY" -c "import optopsy; print('optopsy', optopsy.__name__, 'ready')"
