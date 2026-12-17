#!/usr/bin/env python3
"""
Secret Scanner — Detects hardcoded API keys, private keys, JWTs, webhook URLs,
hardcoded DB DSNs, and high-entropy secret assignments. Always redacts matched
secret values in findings so reports never leak raw credentials.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.audit_schema import (
    add_common_cli_args,
    build_report,
    emit_report,
    iter_target_files,
    make_finding,
    should_fail,
)

SKIP_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".pdf",
    ".zip", ".tar", ".gz", ".7z", ".woff", ".woff2", ".ttf", ".eot",
    ".mp3", ".mp4", ".wav", ".db", ".sqlite", ".pyc", ".exe", ".dll", ".so",
}

SECRET_RULES = [
    ("SEC-001", "critical", "PRIVATE_KEY_BLOCK", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"), "Private key material detected in source file."),
    ("SEC-002", "critical", "AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "Hardcoded AWS Access Key ID detected."),
    ("SEC-003", "critical", "GITHUB_TOKEN", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{22,}\b"), "Hardcoded GitHub personal access token detected."),
    ("SEC-004", "critical", "OPENAI_OR_STRIPE_KEY", re.compile(r"\b(?:sk-(?:live|test|proj)?-?[A-Za-z0-9]{20,}|rk_live_[A-Za-z0-9]{20,})\b"), "Hardcoded API secret key (OpenAI/Stripe-style) detected."),
    ("SEC-005", "high", "GOOGLE_API_KEY", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), "Hardcoded Google API key detected."),
    ("SEC-006", "high", "SLACK_OR_DISCORD_WEBHOOK", re.compile(r"https://(?:hooks\.slack\.com/services/[A-Z0-9]+/[A-Z0-9]+/[A-Za-z0-9]+|discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9_\-]+)"), "Hardcoded Slack/Discord webhook URL detected."),
    ("SEC-007", "high", "JWT_TOKEN_LITERAL", re.compile(r"\beyJ[A-Za-z0-9_\-]{12,}\.eyJ[A-Za-z0-9_\-]{12,}\.[A-Za-z0-9_\-]{12,}\b"), "Hardcoded JWT token literal detected."),
    ("SEC-008", "high", "HARDCODED_DB_DSN", re.compile(r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^/\s:@\"']+:[^/\s@\"']{4,}@[^\s\"']+"), "Database or broker connection string with embedded password detected."),
]

ASSIGN_RE = re.compile(
    r"""(?i)\b([a-z0-9_]*(?:secret|api[_-]?key|token|passwd|password|private[_-]?key|client[_-]?secret)[a-z0-9_]*)\s*[:=]\s*['"]([A-Za-z0-9+/=_\-]{18,})['"]"""
)

PLACEHOLDER_HINTS = ("example", "placeholder", "dummy", "changeme", "your_", "redacted", "xxxx", "test-session", "fake")


def _shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    freq = {ch: s.count(ch) / len(s) for ch in set(s)}
    return -sum(p * math.log2(p) for p in freq.values())


def _redact(line: str, match_str: str) -> str:
    if len(match_str) <= 8:
        masked = "***REDACTED***"
    else:
        masked = f"{match_str[:4]}***REDACTED***{match_str[-2:]}"
    return line.replace(match_str, masked).strip()[:140]


def scan_secrets(target: str | Path, *, skip_tests: bool = False) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []

    for fp, rel in iter_target_files(target):
        if fp.suffix.lower() in SKIP_EXTS or fp.name in {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}:
            continue
        if skip_tests and ("tests/" in rel or rel.startswith("tests/") or "test_" in fp.name):
            continue
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        for lineno, line in enumerate(text.splitlines(), 1):
            low = line.lower()
            if "secret-scan:ignore" in low or "nosec" in low:
                continue

            matched_line = False
            for fid, sev, rule, pat, msg in SECRET_RULES:
                m = pat.search(line)
                if m:
                    val = m.group(0)
                    if any(h in val.lower() for h in PLACEHOLDER_HINTS):
                        continue
                    findings.append(
                        make_finding(
                            fid=fid,
                            severity=sev,
                            category="secret",
                            file=rel,
                            line=lineno,
                            rule=rule,
                            message=msg,
                            suggestion="Move credential to environment variables or a secret manager and rotate if exposed.",
                            snippet=_redact(line, val),
                        )
                    )
                    matched_line = True
                    break

            if not matched_line:
                am = ASSIGN_RE.search(line)
                if am:
                    val = am.group(2)
                    if not any(h in val.lower() for h in PLACEHOLDER_HINTS) and _shannon_entropy(val) >= 3.6:
                        findings.append(
                            make_finding(
                                fid="SEC-009",
                                severity="high",
                                category="secret",
                                file=rel,
                                line=lineno,
                                rule="HIGH_ENTROPY_SECRET",
                                message=f"High-entropy secret literal assigned to `{am.group(1)}`.",
                                suggestion="Load sensitive values from environment variables instead of hardcoding.",
                                snippet=_redact(line, val),
                            )
                        )

    return build_report(tool="secret_scanner", target=target, findings=findings)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Static secret & credential scanner (redacted output)")
    add_common_cli_args(p)
    p.add_argument("--skip-tests", action="store_true", help="Skip test fixture directories")
    args = p.parse_args(argv)

    rep = scan_secrets(args.target, skip_tests=args.skip_tests)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())
