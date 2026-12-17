---
name: git-release-engineering
description: >-
  Manage clean Git history, Conventional Commits, SemVer versioning, automated
  changelogs, multi-OS CI/CD release matrices, artifact checksum/signature
  verification, and safe rollback plans.
triggers:
  - release
  - semver
  - changelog
  - conventional commits
  - git
  - branch
  - tag
  - rollback
  - ci matrix
tools:
  - tools/license_compliance_auditor.py
  - tools/secret_scanner.py
  - memory:search_memory
priority: medium
---

# Git & Release Engineering

Releases should be boring, repeatable, and reversible in under five minutes.

## 1. Branch, Commit & Versioning Discipline
- **Conventional Commits**: Format commit messages as `<type>(<scope>): <imperative summary>` (`feat:`, `fix:`, `refactor:`, `perf:`, `docs:`, `test:`, `chore:`, `ci:`). Mark breaking changes with `!:` and a `BREAKING CHANGE:` footer.
- **Strict SemVer (`MAJOR.MINOR.PATCH`)**: Increment `MAJOR` on breaking API/contract changes, `MINOR` on backward-compatible features, and `PATCH` on backward-compatible fixes. Keep `VERSION`, package manifests, and Git tag (`vX.Y.Z`) synchronized.
- **Keep a Changelog**: Group release notes cleanly under `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, and `Security`.

## 2. CI/CD Release Gate & Rollback Readiness
- **Pre-Tag Mandatory Gate**: Never tag a release until:
  1. Full test suite + static typecheck + linter exit `0` across target OS/runtime matrix.
  2. Secret scan (`tools/secret_scanner.py`) and license check (`tools/license_compliance_auditor.py`) report `0` blockers.
  3. Production artifacts build deterministically with SHA-256 checksums (`SHA256SUMS.txt`).
- **Safe Remote History**: Never `git push --force` to shared `main`/`release` branches; inspect `git ls-remote` and merge/rebase cleanly before pushing.
- **Documented Rollback**: Every release retains the previous artifact/tag and a tested 1-step rollback procedure.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** force-push over shared `main` or rewrite published release tags.
- **NEVER** bundle unrelated refactors, formatting sweeps, and urgent hotfixes into one giant commit.
- **NEVER** publish a release from a dirty working tree with untracked temporary files or local `.env`/`.db` artifacts.

## 4. Verification Commands
```bash
git status --short
python tools/secret_scanner.py . --fail-on high
python tools/license_compliance_auditor.py . --fail-on high
```

## 5. Pre-Delivery Checklist
- [ ] `VERSION`, `CHANGELOG.md`, and planned `vX.Y.Z` tag match verbatim.
- [ ] Working tree is clean; zero secrets, caches, or local DBs staged.
- [ ] All CI tests, builds, and security/license gates passed fresh.
