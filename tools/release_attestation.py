#!/usr/bin/env python3
"""
Release Checksum & Minimal SPDX-lite SBOM Generator/Verifier (`tools/release_attestation.py`).

Generates `SHA256SUMS.txt` and `sbom.json` for built release artifacts (`dist/*`)
using pure Python stdlib so CI and users can verify artifact integrity offline.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def generate_attestations(dist_dir: Path, *, repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    dist_dir = dist_dir.resolve()
    if not dist_dir.is_dir():
        raise FileNotFoundError(f"Distribution directory not found: {dist_dir}")

    version = (repo_root / "VERSION").read_text(encoding="utf-8").strip() if (repo_root / "VERSION").exists() else "0.0.0"
    artifacts = sorted(
        p for p in dist_dir.iterdir()
        if p.is_file() and p.name not in ("SHA256SUMS.txt", "sbom.json")
    )
    if not artifacts:
        raise ValueError(f"No release artifacts found in {dist_dir}")

    sum_lines: List[str] = []
    artifact_entries: List[Dict[str, Any]] = []
    for art in artifacts:
        digest = sha256_file(art)
        sum_lines.append(f"{digest}  {art.name}")
        artifact_entries.append({
            "filename": art.name,
            "size_bytes": art.stat().st_size,
            "sha256": digest,
        })

    sums_path = dist_dir / "SHA256SUMS.txt"
    sums_path.write_text("\n".join(sum_lines) + "\n", encoding="utf-8")

    req_file = repo_root / "requirements.txt"
    deps: List[str] = []
    if req_file.exists():
        for ln in req_file.read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            if s and not s.startswith("#"):
                deps.append(s)

    sbom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "component": {
                "type": "application",
                "name": "engram-hub",
                "version": version,
                "licenses": [{"license": {"id": "MIT"}}],
            },
        },
        "artifacts": artifact_entries,
        "components": [{"type": "library", "name": d} for d in deps],
    }
    sbom_path = dist_dir / "sbom.json"
    sbom_path.write_text(json.dumps(sbom, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"ok": True, "sums_path": str(sums_path), "sbom_path": str(sbom_path), "artifacts": artifact_entries}


def verify_checksums(dist_dir: Path) -> Dict[str, Any]:
    dist_dir = dist_dir.resolve()
    sums_path = dist_dir / "SHA256SUMS.txt"
    if not sums_path.is_file():
        raise FileNotFoundError(f"SHA256SUMS.txt not found in {dist_dir}")
    verified: List[str] = []
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        expected, fname = s.split(None, 1)
        target = dist_dir / fname.strip()
        if not target.is_file():
            raise FileNotFoundError(f"Artifact listed in SHA256SUMS.txt is missing: {fname}")
        actual = sha256_file(target)
        if actual != expected:
            raise ValueError(f"Checksum mismatch for {fname}: expected {expected}, got {actual}")
        verified.append(fname.strip())
    return {"ok": True, "verified": verified}


def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Generate or verify SHA256SUMS.txt and sbom.json for release artifacts")
    sub = p.add_subparsers(dest="cmd", required=True)
    p_gen = sub.add_parser("generate")
    p_gen.add_argument("dist_dir", nargs="?", default="dist")
    p_ver = sub.add_parser("verify")
    p_ver.add_argument("dist_dir", nargs="?", default="dist")
    args = p.parse_args(argv)
    if args.cmd == "generate":
        print(json.dumps(generate_attestations(Path(args.dist_dir)), indent=2))
        return 0
    print(json.dumps(verify_checksums(Path(args.dist_dir)), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
