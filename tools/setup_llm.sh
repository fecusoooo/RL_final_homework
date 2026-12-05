#!/usr/bin/env bash
# CPU-only, isolated installation; downloads are explicit. Invoke with /bin/bash.
# /bin/bash tools/setup_llm.sh                  installs the Python environment
# /bin/bash tools/setup_llm.sh --download-model downloads pinned model artifacts
# Actual installed versions are recorded in env/llm-*.lock.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PREFIX="$ROOT/.conda/llm"
CACHE="$ROOT/work/runtime/llm-cache"
mkdir -p "$CACHE" "$ROOT/work/downloads/llm" "$ROOT/results/stage1"
exec > >(tee -a "$ROOT/results/stage1/llm-setup.log") 2>&1
export CONDA_PKGS_DIRS="$CACHE/conda-pkgs" PIP_CACHE_DIR="$CACHE/pip"
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=8 MKL_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8
export HF_HOME="$CACHE/huggingface" TOKENIZERS_PARALLELISM=false
set -x
date --iso-8601=seconds
# This mode is explicit: inference never invokes it. HF_ENDPOINT can select the
# official host; this workstation needs the public mirror, not an inference API.
if [[ "${1:-}" == "--download-model" ]]; then
  export MODEL_DOWNLOAD_ENDPOINT="${HF_ENDPOINT:-https://hf-mirror.com}"
  export MODEL_ROOT="$ROOT/work/runtime/models/Qwen2.5-Coder-1.5B-Instruct"
  export MODEL_DOWNLOAD_LOG="$ROOT/work/downloads/llm"
  "$PREFIX/bin/python" - <<'PY'
import hashlib
import json
import os
from pathlib import Path
import subprocess
from datetime import datetime, timezone

model_id = "Qwen/Qwen2.5-Coder-1.5B-Instruct"
revision = "2e1fd397ee46e1388853d2af2c993145b0f1098a"
endpoint = os.environ["MODEL_DOWNLOAD_ENDPOINT"].rstrip("/")
destination = Path(os.environ["MODEL_ROOT"])
download_log = Path(os.environ["MODEL_DOWNLOAD_LOG"])
destination.mkdir(parents=True, exist_ok=True)
files = ["config.json", "generation_config.json", "tokenizer_config.json",
         "tokenizer.json", "vocab.json", "merges.txt", "LICENSE", "model.safetensors"]
manifest = {"model_id": model_id, "revision": revision, "license": "apache-2.0",
            "official_repository": "https://huggingface.co/" + model_id,
            "download_endpoint": endpoint, "downloaded_at": datetime.now(timezone.utc).isoformat(),
            "identity_note": "Mirror-delivered official repository identity and revision; no independent upstream signature verification.",
            "files": {}}
for filename in files:
    path = destination / filename
    url = f"{endpoint}/{model_id}/resolve/{revision}/{filename}"
    if not path.exists():
        partial = path.with_name(path.name + ".part")
        command = ["curl", "--fail", "--location", "--retry", "3", "--connect-timeout", "20",
                   "--max-time", "1800", "--dump-header", str(download_log / (filename + ".headers")),
                   "--output", str(partial), url]
        print(json.dumps({"command": command}), flush=True)
        subprocess.run(command, check=True)
        partial.rename(path)
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(block)
    checksum = digest.hexdigest()
    if filename == "model.safetensors":
        # SHA256 advertised by the mirror resolver's X-Linked-ETag header.
        expected = "c1b9b30e907950516ba3c646bdf570d8084c25a6410a0cdca80cf04b11bc13a8"
        if checksum != expected or path.stat().st_size != 3087467144:
            raise ValueError("Downloaded model weight hash/size does not match pinned resolver metadata")
    manifest["files"][filename] = {"sha256": checksum, "bytes": path.stat().st_size, "url": url}
    print(json.dumps({"file": filename, **manifest["files"][filename]}), flush=True)
(destination / "provenance.json").write_text(json.dumps(manifest, indent=2) + "\n")
PY
  exit 0
fi
CONDA="${CONDA_EXE:-$HOME/miniconda3/bin/conda}"
if [[ ! -x "$PREFIX/bin/python" ]]; then
  "$CONDA" create --yes --override-channels --channel conda-forge --prefix "$PREFIX" python=3.10 pip setuptools wheel
fi
"$PREFIX/bin/python" -m pip install --only-binary=:all: --index-url https://download.pytorch.org/whl/cpu 'torch==2.5.1+cpu'
"$PREFIX/bin/python" -m pip install 'transformers==4.46.3' 'huggingface-hub==0.36.0' 'safetensors==0.4.5' 'numpy==1.26.4' 'protobuf==3.20.3'
# Build from private copies so packaging never writes into the source checkouts.
for repository in LLM-PySC2 StratagemDSL-RL; do
  target="$CACHE/sources/$repository"
  if [[ ! -d "$target" ]]; then
    mkdir -p "$target"
    tar -C "$ROOT/work/repos/$repository" --exclude=.git -cf - . | tar -C "$target" -xf -
  fi
done
"$PREFIX/bin/python" -m pip install "$CACHE/sources/StratagemDSL-RL" "$CACHE/sources/LLM-PySC2"
"$PREFIX/bin/python" -m pip freeze --all > "$ROOT/env/llm-requirements.lock"
"$CONDA" list --prefix "$PREFIX" --explicit > "$ROOT/env/llm-conda-explicit.lock"
date --iso-8601=seconds
