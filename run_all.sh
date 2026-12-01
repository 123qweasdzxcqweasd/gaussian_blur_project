#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/bootstrap_toolchain.py
.venv/bin/python scripts/verify_inputs.py
.venv/bin/python scripts/run.py --stage all --profile "${1:-full}" --compiler "$(cat work/compiler_path.txt)"
