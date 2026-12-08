#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command -v git-lfs >/dev/null || { echo 'Install git-lfs first (see CLOUD_SETUP.txt).'; exit 1; }
git lfs install --local
git lfs pull
python3 -m venv .venv-renderer
.venv-renderer/bin/python -m pip install -r requirements-cloud.txt
.venv-renderer/bin/python scripts/validate_cloud.py
