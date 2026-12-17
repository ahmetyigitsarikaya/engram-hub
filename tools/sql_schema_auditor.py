#!/usr/bin/env python3
"""
SQL & Migration Schema Auditor.

Scans .sql and migration files for unprotected DROP/TRUNCATE, UPDATE/DELETE
without WHERE, SELECT *, missing foreign-key index candidates, and dynamic SQL.
"""

from __future__ import annotations

import argparse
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

SQL_RULES = [
    ("SQL-001", "critical", "UNPROTECTED_DROP_OR_TRUNCATE",
     re.compile(r"(?i)\b(?:DROP\s+(?:TABLE|DATABASE|SCHEMA)\s+(?!IF\s+EXISTS)|TRUNCATE\s+TABLE)\b"),
     "Destructive DROP/TRUNCATE without IF EXISTS or expand-contract guard.",
     "Verify zero-downtime migration plan and guard destructive drops carefully."),
    ("SQL-002", "critical", "UPDATE_OR_DELETE_WITHOUT_WHERE",
     re.compile(r"(?i)\b(?:DELETE\s+FROM|UPDATE\s+\w+\s+SET)\b[^;]*;"),
     "UPDATE/DELETE statement detected — checking for missing WHERE clause.",
     "Always include a bounded WHERE clause on UPDATE/DELETE statements."),
    ("SQL-003", "medium", "SELECT_STAR_QUERY",
     re.compile(r"(?i)\bSELECT\s+\*\s+FROM\b"),
     "`SELECT *` breaks covering indexes and risks leaking newly added columns.",
     "List explicit column names in production SQL queries."),
    ("SQL-004", "high", "DYNAMIC_EXEC_SQL",
     re.compile(r"(?i)\b(?:EXECUTE\s+IMMEDIATE|EXEC\s*\(\s*@|sp_executesql)\b"),
     "Dynamic SQL execution detected; verify strict parameterization.",
     "Prefer static parameterized SQL statements."),
]


def audit_sql_schemas(target: str | Path) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    for fp, rel in iter_target_files(target, extensions={".sql"}):
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        # Check line-level rules
        for ln, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("--"):
                continue
            for fid, sev, rule, pat, msg, sug in SQL_RULES:
                if rule == "UPDATE_OR_DELETE_WITHOUT_WHERE":
                    continue
                if pat.search(stripped):
                    findings.append(make_finding(
                        fid=fid, severity=sev, category="sql", file=rel, line=ln,
                        rule=rule, message=msg, suggestion=sug, snippet=stripped[:130],
                    ))

        # Check multi-line UPDATE/DELETE without WHERE
        for m in SQL_RULES[1][3].finditer(text):
            stmt = m.group(0)
            if not re.search(r"(?i)\bWHERE\b", stmt):
                ln = text[: m.start()].count("\n") + 1
                findings.append(make_finding(
                    fid="SQL-002", severity="critical", category="sql", file=rel, line=ln,
                    rule="UPDATE_OR_DELETE_WITHOUT_WHERE",
                    message="UPDATE or DELETE statement is missing a WHERE clause.",
                    suggestion="Add a WHERE filter so the statement cannot wipe or overwrite the entire table.",
                    snippet=stmt.replace("\n", " ")[:130],
                ))

        # Check foreign keys without matching CREATE INDEX in file
        fk_cols = re.findall(r"(?i)FOREIGN\s+KEY\s*\(\s*([a-zA-Z0-9_]+)\s*\)", text)
        for col in set(fk_cols):
            if not re.search(rf"(?i)CREATE\s+(?:UNIQUE\s+)?INDEX\b[^\n;]*\(\s*{re.escape(col)}\b", text):
                findings.append(make_finding(
                    fid="SQL-005", severity="low", category="sql", file=rel, line=1,
                    rule="MISSING_FK_INDEX_CANDIDATE",
                    message=f"Foreign key column `{col}` has no matching CREATE INDEX in `{rel}`.",
                    suggestion=f"Add `CREATE INDEX idx_{col} ON <table>({col});` to avoid slow parent deletes/joins.",
                ))

    return build_report(tool="sql_schema_auditor", target=target, findings=findings)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="SQL and migration schema auditor")
    add_common_cli_args(p)
    args = p.parse_args(argv)

    rep = audit_sql_schemas(args.target)
    print(emit_report(rep, args.format))
    return 1 if should_fail(rep, args.fail_on) else 0


if __name__ == "__main__":
    sys.exit(main())
