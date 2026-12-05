#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
python3 tools/prepare_sources.py
PREFIX="$ROOT/.conda/sc2"
LOG_DIR="$ROOT/results/stage1/setup-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$LOG_DIR"
exec > >(tee "$LOG_DIR/setup.log") 2>&1
if [[ ! -x "$PREFIX/bin/python" ]]; then
    if [[ -f env/sc2-conda-explicit.txt ]]; then
        conda create -y -p "$PREFIX" --file env/sc2-conda-explicit.txt
    else
        conda create -y -p "$PREFIX" --override-channels -c conda-forge python=3.10 pip 'setuptools<81' graphviz
    fi
fi
source env/activate-sc2.sh
if [[ -f env/sc2-requirements.lock.txt ]]; then
    python -m pip install --extra-index-url https://download.pytorch.org/whl/cpu \
        --report "$LOG_DIR/pip-report.json" -r env/sc2-requirements.lock.txt
else
    python -m pip install --report "$LOG_DIR/pip-report.json" -r env/sc2-requirements.in
    python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.5.1+cpu'
fi
python -m pip install -e './work/repos/StratagemDSL-RL[net]' ./work/repos/smac
python work/repos/StratagemDSL-MARL/install.py --sc2te ./work/repos/sc2te_env --link
printf 'Environment installed. Source env/activate-sc2.sh; SC2 runtime installation is separate.\n'
