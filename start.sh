#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
exec python3 src/osint_bot/runtime/run_all.py
