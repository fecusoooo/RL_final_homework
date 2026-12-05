#!/usr/bin/env python3
"""Run a pinned local instruction model on CPU and preserve its unedited response.

Example:
  .conda/llm/bin/python tools/local_generate.py --prompt prompt.txt --output reply.json

No installation, network access, remote inference, or answer postprocessing occurs.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import random
import sys
import time
from datetime import datetime, timezone


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--model", type=Path, default=root / "work/runtime/models/Qwen2.5-Coder-1.5B-Instruct")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-new-tokens", type=int, default=512)
    parser.add_argument("--threads", type=int, choices=range(1, 9), default=8)
    args = parser.parse_args()
    if args.max_new_tokens < 1:
        parser.error("--max-new-tokens must be positive")
    if args.prompt.resolve() == args.output.resolve():
        parser.error("prompt and output must be different files")

    # Set before importing either library. Only local file paths reach HF loaders.
    os.environ.update({
        "CUDA_VISIBLE_DEVICES": "",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_DATASETS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "TOKENIZERS_PARALLELISM": "false",
        "OMP_NUM_THREADS": str(args.threads),
        "MKL_NUM_THREADS": str(args.threads),
        "OPENBLAS_NUM_THREADS": str(args.threads),
        "HF_HOME": str(root / "work/runtime/llm-cache/huggingface"),
    })
    started = time.perf_counter()
    record = {
        "status": "running",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "command": [sys.executable, *sys.argv],
        "model_path": str(args.model.resolve()),
        "prompt_path": str(args.prompt.resolve()),
        "parameters": {"seed": args.seed, "max_new_tokens": args.max_new_tokens,
                       "do_sample": False, "device": "cpu", "dtype": "float32",
                       "threads": args.threads, "trust_remote_code": False,
                       "local_files_only": True},
        "hardware": {"platform": platform.platform(), "machine": platform.machine(),
                     "logical_cpus": os.cpu_count(), "cuda_visible_devices": ""},
    }
    exit_code = 0
    try:
        model_path = args.model.resolve(strict=True)
        manifest = json.loads((model_path / "provenance.json").read_text(encoding="utf-8"))
        record["model_id"] = manifest["model_id"]
        record["model_revision"] = manifest["revision"]
        record["model_license"] = manifest["license"]
        record["model_provenance"] = str(model_path / "provenance.json")
        prompt_bytes = args.prompt.read_bytes()
        prompt = prompt_bytes.decode("utf-8")
        record["prompt_sha256"] = hashlib.sha256(prompt_bytes).hexdigest()
        record["prompt"] = prompt

        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        random.seed(args.seed)
        torch.manual_seed(args.seed)
        torch.set_num_threads(args.threads)
        torch.set_num_interop_threads(1)
        record["versions"] = {name: importlib.metadata.version(name)
                              for name in ("torch", "transformers", "huggingface-hub", "safetensors")}
        record["versions"]["python"] = platform.python_version()
        loading = time.perf_counter()
        tokenizer = AutoTokenizer.from_pretrained(str(model_path), local_files_only=True, trust_remote_code=False)
        model = AutoModelForCausalLM.from_pretrained(
            str(model_path), local_files_only=True, trust_remote_code=False,
            torch_dtype=torch.float32,
        ).to("cpu").eval()
        record["load_seconds"] = time.perf_counter() - loading
        messages = [{"role": "user", "content": prompt}]
        rendered = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(rendered, return_tensors="pt", add_special_tokens=False)
        input_tokens = inputs["input_ids"].shape[-1]
        if input_tokens + args.max_new_tokens > model.config.max_position_embeddings:
            raise ValueError("Prompt plus requested generation exceeds model context; no silent truncation is allowed")
        record["input_tokens"] = input_tokens
        record["chat_template"] = tokenizer.chat_template
        generation_start = time.perf_counter()
        with torch.inference_mode():
            output = model.generate(
                **inputs, max_new_tokens=args.max_new_tokens, do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
            )
        record["generation_seconds"] = time.perf_counter() - generation_start
        generated = output[0, input_tokens:]
        record["output_token_ids"] = generated.tolist()
        record["output_tokens"] = generated.numel()
        record["raw_response"] = tokenizer.decode(generated, skip_special_tokens=False)
        record["response"] = tokenizer.decode(generated, skip_special_tokens=True)
        record["stop_reason"] = "eos" if generated.numel() and generated[-1].item() == tokenizer.eos_token_id else "length"
        record["status"] = "success"
    except Exception as exc:
        import traceback
        record["status"] = "error"
        record["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        print(record["error"]["traceback"], file=sys.stderr)
        exit_code = 1
    finally:
        record["total_seconds"] = time.perf_counter() - started
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": record["status"], "output": str(args.output),
                          "total_seconds": record["total_seconds"]}, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
