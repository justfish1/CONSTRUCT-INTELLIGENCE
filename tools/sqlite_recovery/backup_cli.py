"""Operational CLI for CONSTRUCT INTELLIGENCE SQLite recovery."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from recovery import RecoveryError, create_backup, prune_backups, restore_backup, verify_backup


def _paths() -> tuple[Path, Path]:
    database = os.environ.get("CI_OPERATIONAL_DB")
    backup_dir = os.environ.get("CI_BACKUP_DIR")
    if not database or not backup_dir:
        raise RecoveryError("Set CI_OPERATIONAL_DB and CI_BACKUP_DIR before running recovery commands")
    return Path(database), Path(backup_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CONSTRUCT INTELLIGENCE SQLite backup and recovery")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("backup", help="create a verified timestamped backup")
    verify_parser = commands.add_parser("verify", help="verify a backup file")
    verify_parser.add_argument("backup")
    restore_parser = commands.add_parser("restore", help="restore a verified backup (requires stopped app)")
    restore_parser.add_argument("backup")
    restore_parser.add_argument("--sha256", required=True, help="expected SHA-256 from a trusted channel")
    prune_parser = commands.add_parser("prune", help="apply verified backup retention")
    prune_parser.add_argument("--keep", type=int, default=14)
    prune_parser.add_argument("--older-than-days", type=int, default=30)
    args = parser.parse_args(argv)
    try:
        if args.command == "verify":
            result = verify_backup(args.backup)
        elif args.command == "restore":
            database, _ = _paths()
            print("WARNING: stop the API and close all DB connections before restore.", file=sys.stderr)
            result = restore_backup(args.backup, database, args.sha256)
        else:
            database, backup_dir = _paths()
            if args.command == "backup":
                backup_dir.mkdir(parents=True, exist_ok=True)
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                result = create_backup(database, backup_dir / f"operational-{stamp}.db")
            else:
                result = prune_backups(backup_dir, keep=args.keep, older_than_days=args.older_than_days)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except RecoveryError as exc:
        print(f"recovery error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
