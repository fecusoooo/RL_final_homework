#!/usr/bin/env python3
"""Recreate locked dependency checkouts without touching original course folders."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    manifest = json.loads((ROOT / "env/upstreams.json").read_text(encoding="utf-8"))
    for repo in manifest["repositories"]:
        destination = ROOT / repo["path"]
        if destination.exists():
            head = subprocess.check_output(
                ["git", "-C", str(destination), "rev-parse", "HEAD"], text=True
            ).strip()
            base = subprocess.run(
                ["git", "-C", str(destination), "merge-base", "--is-ancestor", repo["revision"], head]
            )
            if base.returncode:
                raise RuntimeError(f"{destination}: existing checkout is not based on {repo['revision']}; leave unchanged")
            print(f"KEEP {repo['name']} {head}")
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "clone", "--no-checkout", repo["url"], str(destination)], check=True)
            subprocess.run(
                ["git", "-C", str(destination), "switch", "-c", manifest["working_branch"], repo["revision"]],
                check=True,
            )
            print(f"CREATED {repo['name']} {repo['revision']}")
        for relative_patch in repo.get("patches", []):
            patch = ROOT / relative_patch
            reverse = subprocess.run(
                ["git", "-C", str(destination), "apply", "--reverse", "--check", str(patch)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if reverse.returncode == 0:
                print(f"KEEP PATCH {relative_patch}")
                continue
            subprocess.run(["git", "-C", str(destination), "apply", "--check", str(patch)], check=True)
            subprocess.run(["git", "-C", str(destination), "apply", str(patch)], check=True)
            print(f"APPLIED {relative_patch}")


if __name__ == "__main__":
    main()
