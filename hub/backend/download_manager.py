#!/usr/bin/env python3
"""
Background Store Download Manager (`hub/backend/download_manager.py`).

Runs remote/community bundle installs off the request thread with live
progress, per-package security scanning, failure isolation, and thread-safe
status snapshots for the Hub's bottom-left download status panel.
"""

from __future__ import annotations

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from hub.backend.registry_service import (
    StagingManager,
    install_mcp_from_catalog,
    package_download_url,
    sync_installed_apps,
)

MAX_REPORTED_FAILURES = 25

_SNAPSHOT_KEYS = (
    "job_id",
    "bundle_id",
    "bundle_name",
    "kind",
    "status",
    "started_at",
    "finished_at",
    "total",
    "completed",
    "installed",
    "skipped",
    "failed",
    "estimated_size_kb",
    "downloaded_bytes",
    "current_package_id",
    "current_package_name",
    "error",
)


class DownloadInProgressError(RuntimeError):
    """Raised when a different bundle download job is already running."""

    def __init__(self, message: str, job: Dict[str, Any]) -> None:
        super().__init__(message)
        self.job = job


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _public_job(job: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not job:
        return None
    out: Dict[str, Any] = {key: job.get(key) for key in _SNAPSHOT_KEYS}
    total = int(job.get("total") or 0)
    completed = int(job.get("completed") or 0)
    out["downloaded_kb"] = round(int(job.get("downloaded_bytes") or 0) / 1024.0, 1)
    out["percent"] = int(round(100 * completed / total)) if total else (100 if job.get("finished_at") else 0)
    out["failures"] = [dict(item) for item in (job.get("failures") or [])]
    out["failures_total"] = int(job.get("failed") or 0)
    started = job.get("_started_monotonic")
    if started is not None:
        finished = job.get("_finished_monotonic")
        end = float(finished) if finished is not None else time.monotonic()
        out["elapsed_seconds"] = max(0, int(end - float(started)))
    return out


def _already_installed(repo_root: Path, pkg: Dict[str, Any]) -> bool:
    pid = str(pkg.get("id") or "")
    ptype = pkg.get("type")
    if ptype == "skill":
        return (repo_root / "skills" / pid / "SKILL.md").exists()
    if ptype == "workflow":
        return (repo_root / "workflows" / f"{pid}.md").exists()
    if ptype == "tool":
        return (repo_root / "tools" / f"{pid.replace('-', '_')}.py").exists()
    return False


class DownloadManager:
    """Single-flight background bundle installer with observable progress."""

    def __init__(self, *, staging: StagingManager, max_workers: int = 6) -> None:
        self._staging = staging
        self._max_workers = max(1, int(max_workers))
        self._lock = threading.RLock()
        self._config_lock = threading.Lock()
        self._active: Optional[Dict[str, Any]] = None
        self._last: Optional[Dict[str, Any]] = None

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "active": _public_job(self._active),
                "last": _public_job(self._last),
                "checked_at": _utc_now(),
            }

    def start_bundle_job(
        self,
        bundle: Dict[str, Any],
        packages: List[Dict[str, Any]],
        *,
        repo_root: Path,
        home_dir: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Start installing a bundle in a daemon worker thread; returns immediately."""
        if not packages:
            raise ValueError("Bundle has no installable packages.")

        worker: Optional[threading.Thread] = None
        with self._lock:
            if self._active is not None:
                if self._active.get("bundle_id") == bundle.get("id"):
                    return {"already_running": True, "job": _public_job(self._active)}
                raise DownloadInProgressError(
                    f"Another download is already running: {self._active.get('bundle_name')}",
                    _public_job(self._active) or {},
                )

            estimated = bundle.get("estimated_size_kb")
            if (
                isinstance(estimated, bool)
                or not isinstance(estimated, (int, float))
                or estimated <= 0
            ):
                estimated = sum(int(p.get("estimated_size_kb") or 0) for p in packages)

            job: Dict[str, Any] = {
                "job_id": uuid.uuid4().hex[:12],
                "bundle_id": str(bundle.get("id") or ""),
                "bundle_name": str(bundle.get("name") or bundle.get("id") or "Bundle"),
                "kind": "bundle",
                "status": "running",
                "started_at": _utc_now(),
                "finished_at": None,
                "total": len(packages),
                "completed": 0,
                "installed": 0,
                "skipped": 0,
                "failed": 0,
                "estimated_size_kb": int(round(float(estimated))),
                "downloaded_bytes": 0,
                "current_package_id": "",
                "current_package_name": "",
                "failures": [],
                "error": None,
                "_started_monotonic": time.monotonic(),
                "_finished_monotonic": None,
            }
            worker = threading.Thread(
                target=self._run_bundle_job,
                args=(job, list(packages), repo_root, home_dir),
                name=f"engram-download-{job['job_id']}",
                daemon=True,
            )
            self._active = job
            try:
                worker.start()
            except Exception:
                self._active = None
                raise

        return {"already_running": False, "job": _public_job(job)}

    def _run_bundle_job(
        self,
        job: Dict[str, Any],
        packages: List[Dict[str, Any]],
        repo_root: Path,
        home_dir: Optional[Path],
    ) -> None:
        fatal_error: Optional[str] = None
        try:
            worker_count = min(self._max_workers, max(1, len(packages)))
            with ThreadPoolExecutor(
                max_workers=worker_count, thread_name_prefix="engram-pkg"
            ) as pool:
                futures = {
                    pool.submit(self._process_package, job, pkg, repo_root, home_dir): pkg
                    for pkg in packages
                }
                for future in as_completed(futures):
                    pkg = futures[future]
                    try:
                        outcome = future.result()
                    except Exception as exc:
                        outcome = {"status": "failed", "error": str(exc), "bytes": 0}
                    self._record_outcome(job, pkg, outcome)

            if job.get("installed", 0) > 0:
                try:
                    with self._config_lock:
                        sync_installed_apps(repo_root, home_dir=home_dir)
                except Exception as exc:
                    with self._lock:
                        job["error"] = f"Installed, but connected app sync warned: {exc}"
        except Exception as exc:
            fatal_error = str(exc)
            with self._lock:
                job["error"] = fatal_error
        finally:
            with self._lock:
                if fatal_error:
                    job["status"] = "failed"
                elif job["failed"] == 0:
                    job["status"] = "completed"
                elif job["installed"] > 0 or job["skipped"] > 0:
                    job["status"] = "completed_with_errors"
                else:
                    job["status"] = "failed"
                job["finished_at"] = _utc_now()
                job["_finished_monotonic"] = time.monotonic()
                job["current_package_id"] = ""
                job["current_package_name"] = ""
                if self._active is job:
                    self._active = None
                self._last = job

    def _process_package(
        self,
        job: Dict[str, Any],
        pkg: Dict[str, Any],
        repo_root: Path,
        home_dir: Optional[Path],
    ) -> Dict[str, Any]:
        pid = str(pkg.get("id") or "")
        ptype = str(pkg.get("type") or "")
        name = str(pkg.get("name") or pid)
        stage_id: Optional[str] = None
        downloaded = 0
        try:
            if _already_installed(repo_root, pkg):
                return {"status": "skipped", "bytes": 0}

            src = pkg.get("source") or {}
            kind = src.get("kind")
            if kind == "builtin":
                rel_path = str(src.get("path") or "")
                if rel_path and (repo_root / rel_path).exists():
                    return {"status": "skipped", "bytes": 0}
                return {"status": "failed", "error": "Built-in package file not found.", "bytes": 0}
            if kind != "github":
                return {"status": "failed", "error": "Unsupported package source.", "bytes": 0}

            with self._lock:
                job["current_package_id"] = pid
                job["current_package_name"] = name

            if ptype == "mcp_server":
                with self._config_lock:
                    install_mcp_from_catalog(pkg, repo_root=repo_root, home_dir=home_dir)
                return {"status": "installed", "bytes": 0}

            url = package_download_url(pkg)
            staged = self._staging.stage_from_url(
                url,
                repo_root=repo_root,
                package_id=pid,
                package_type=ptype,
                home_dir=home_dir,
            )
            stage_id = str(staged["stage_id"])
            downloaded = int(staged.get("size_bytes") or 0)
            self._staging.commit_staged(
                stage_id,
                repo_root=repo_root,
                home_dir=home_dir,
                allow_high_risk=False,
                sync=False,
            )
            stage_id = None
            return {"status": "installed", "bytes": downloaded}
        except Exception as exc:
            return {"status": "failed", "error": str(exc) or exc.__class__.__name__, "bytes": downloaded}
        finally:
            if stage_id:
                self._staging.discard_staged(stage_id)

    def _record_outcome(
        self,
        job: Dict[str, Any],
        pkg: Dict[str, Any],
        outcome: Dict[str, Any],
    ) -> None:
        pid = str(pkg.get("id") or "")
        name = str(pkg.get("name") or pid)
        status = str(outcome.get("status") or "failed")
        nbytes = max(0, int(outcome.get("bytes") or 0))
        with self._lock:
            job["completed"] = int(job.get("completed") or 0) + 1
            job["downloaded_bytes"] = int(job.get("downloaded_bytes") or 0) + nbytes
            if status == "installed":
                job["installed"] = int(job.get("installed") or 0) + 1
            elif status == "skipped":
                job["skipped"] = int(job.get("skipped") or 0) + 1
            else:
                job["failed"] = int(job.get("failed") or 0) + 1
                failures = job.setdefault("failures", [])
                if len(failures) < MAX_REPORTED_FAILURES:
                    failures.append(
                        {
                            "package_id": pid,
                            "name": name,
                            "error": str(outcome.get("error") or "Unknown error")[:300],
                        }
                    )
