"""SQLite online backup and guarded restore helpers for CONSTRUCT INTELLIGENCE.

Standalone candidate: callers must close every target DB connection before restore.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class RecoveryError(RuntimeError):
    """Raised when a backup or restore cannot be completed safely."""


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _integrity_check(path: Path) -> None:
    try:
        with sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True) as db:
            rows = db.execute("PRAGMA integrity_check").fetchall()
    except sqlite3.Error as exc:
        raise RecoveryError(f"SQLite integrity check failed: {exc}") from exc
    if rows != [("ok",)]:
        raise RecoveryError(f"SQLite integrity check reported: {rows[:5]!r}")


def _reject_sidecars(target: Path) -> None:
    sidecars = [Path(str(target) + suffix) for suffix in ("-wal", "-shm")]
    present = [str(p) for p in sidecars if p.exists()]
    if present:
        raise RecoveryError(
            "Target has active SQLite sidecar files; close every connection and "
            f"checkpoint/resolve them before restore: {', '.join(present)}"
        )


def _fsync_file(path: Path) -> None:
    with path.open("rb") as stream:
        os.fsync(stream.fileno())


def _fsync_directory(path: Path) -> None:
    """Persist directory-entry changes on POSIX; Windows lacks O_DIRECTORY."""
    if os.name == "nt":
        return
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create_backup(database: str | os.PathLike[str], destination: str | os.PathLike[str]) -> dict[str, Any]:
    """Create a consistent online SQLite backup and a SHA-256 JSON manifest."""
    source = Path(database).expanduser().resolve()
    dest = Path(destination).expanduser().resolve()
    if not source.is_file():
        raise RecoveryError(f"Database does not exist: {source}")
    if source == dest:
        raise RecoveryError("Backup destination must differ from the source database")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise RecoveryError(f"Backup destination already exists: {dest}")

    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".tmp", dir=dest.parent)
    os.close(fd)
    tmp = Path(tmp_name)
    manifest_path = Path(str(dest) + ".manifest.json")
    if manifest_path.exists():
        raise RecoveryError(f"Backup manifest already exists: {manifest_path}")
    try:
        with sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True, timeout=30) as src:
            with sqlite3.connect(tmp, timeout=30) as out:
                src.backup(out, pages=256, sleep=0.05)
                out.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        _integrity_check(tmp)
        digest = _sha256(tmp)
        size = tmp.stat().st_size
        os.replace(tmp, dest)
        _fsync_file(dest)
        _fsync_directory(dest.parent)
        manifest = {
            "format": "construct-intelligence-sqlite-backup-v1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "database_name": source.name,
            "backup_name": dest.name,
            "size_bytes": size,
            "sha256": digest,
            "integrity_check": "ok",
        }
        mfd, mname = tempfile.mkstemp(prefix=f".{manifest_path.name}.", suffix=".tmp", dir=dest.parent)
        try:
            with os.fdopen(mfd, "w", encoding="utf-8") as stream:
                json.dump(manifest, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(mname, manifest_path)
            _fsync_directory(manifest_path.parent)
        finally:
            if os.path.exists(mname):
                os.unlink(mname)
        return manifest
    except Exception:
        if tmp.exists():
            tmp.unlink()
        if dest.exists() and not manifest_path.exists():
            dest.unlink()
        raise


def verify_backup(backup: str | os.PathLike[str], expected_sha256: str | None = None) -> dict[str, Any]:
    """Verify SQLite integrity and the adjacent manifest hash."""
    path = Path(backup).expanduser().resolve()
    if not path.is_file() or path.is_symlink():
        raise RecoveryError(f"Backup does not exist or is not a regular file: {path}")
    _integrity_check(path)
    digest = _sha256(path)
    manifest_path = Path(str(path) + ".manifest.json")
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise RecoveryError("Backup manifest is missing or is not a regular file")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RecoveryError(f"Backup manifest is unreadable: {exc}") from exc
    if manifest.get("format") != "construct-intelligence-sqlite-backup-v1":
        raise RecoveryError("Unsupported backup manifest format")
    if manifest.get("sha256") != digest:
        raise RecoveryError("Backup SHA-256 does not match its manifest")
    if manifest.get("size_bytes") != path.stat().st_size:
        raise RecoveryError("Backup size does not match its manifest")
    if manifest.get("backup_name") != path.name:
        raise RecoveryError("Backup filename does not match its manifest")
    if manifest.get("integrity_check") != "ok":
        raise RecoveryError("Backup manifest does not record a successful integrity check")
    if expected_sha256 is not None and digest.lower() != expected_sha256.lower():
        raise RecoveryError("Backup SHA-256 does not match the expected value")
    return {"backup": str(path), "sha256": digest, "size_bytes": path.stat().st_size,
            "integrity_check": "ok", "manifest": manifest}


def restore_backup(backup: str | os.PathLike[str], target_database: str | os.PathLike[str],
                   expected_sha256: str | None = None) -> dict[str, Any]:
    """Restore a verified backup atomically; all target DB connections must be closed."""
    source = Path(backup).expanduser().resolve()
    target = Path(target_database).expanduser().resolve()
    if source == target:
        raise RecoveryError("Backup and restore target must be different files")
    target.parent.mkdir(parents=True, exist_ok=True)
    _reject_sidecars(target)
    verified = verify_backup(source, expected_sha256)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.restore.", suffix=".tmp", dir=target.parent)
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        with source.open("rb") as inp, tmp.open("wb") as out:
            for chunk in iter(lambda: inp.read(1024 * 1024), b""):
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        _integrity_check(tmp)
        if _sha256(tmp) != verified["sha256"]:
            raise RecoveryError("Staged restore copy failed SHA-256 verification")
        os.replace(tmp, target)
        _fsync_file(target)
        _fsync_directory(target.parent)
        return {"restored_to": str(target), "sha256": verified["sha256"],
                "size_bytes": target.stat().st_size, "integrity_check": "ok"}
    finally:
        if tmp.exists():
            tmp.unlink()


def prune_backups(directory: str | os.PathLike[str], keep: int = 14,
                  older_than_days: int | None = 30) -> dict[str, Any]:
    """Remove only verified backup/manifest pairs beyond retention; leave unknown files."""
    if keep < 1:
        raise RecoveryError("Retention must keep at least one backup")
    if older_than_days is not None and older_than_days < 1:
        raise RecoveryError("older_than_days must be positive or None")
    root = Path(directory).expanduser().resolve()
    if not root.is_dir():
        raise RecoveryError(f"Backup directory does not exist: {root}")
    valid: list[tuple[Path, Path, float]] = []
    skipped: list[str] = []
    for manifest_path in root.glob("*.manifest.json"):
        backup = Path(str(manifest_path)[:-len(".manifest.json")])
        if not backup.is_file() or backup.is_symlink() or manifest_path.is_symlink():
            skipped.append(manifest_path.name)
            continue
        try:
            verify_backup(backup)
            valid.append((backup, manifest_path, backup.stat().st_mtime))
        except (RecoveryError, OSError):
            skipped.append(manifest_path.name)
    valid.sort(key=lambda item: item[2], reverse=True)
    cutoff = None if older_than_days is None else datetime.now(timezone.utc).timestamp() - older_than_days * 86400
    removed: list[str] = []
    for index, (backup, manifest, modified) in enumerate(valid):
        if index < keep or (cutoff is not None and modified >= cutoff):
            continue
        backup.unlink()
        manifest.unlink()
        removed.append(backup.name)
    return {"kept": min(len(valid), keep) if cutoff is None else len(valid) - len(removed),
            "removed": removed, "skipped_unverified": skipped}
