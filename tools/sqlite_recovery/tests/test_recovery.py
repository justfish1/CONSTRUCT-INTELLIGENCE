import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from recovery import RecoveryError, create_backup, restore_backup, verify_backup


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = self.root / "live.db"
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE records(id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
            conn.execute("INSERT INTO records(value) VALUES ('before')")

    def tearDown(self):
        self.tmp.cleanup()

    def test_online_backup_manifest_and_hash(self):
        backup = self.root / "backups" / "day1.db"
        result = create_backup(self.db, backup)
        self.assertEqual(result["integrity_check"], "ok")
        self.assertEqual(result["sha256"], hashlib.sha256(backup.read_bytes()).hexdigest())
        self.assertEqual(verify_backup(backup)["sha256"], result["sha256"])
        self.assertTrue(Path(str(backup) + ".manifest.json").is_file())

    def test_backup_is_consistent_and_independent(self):
        backup = self.root / "backup.db"
        create_backup(self.db, backup)
        with sqlite3.connect(self.db) as conn:
            conn.execute("INSERT INTO records(value) VALUES ('after')")
        with sqlite3.connect(backup) as conn:
            values = [r[0] for r in conn.execute("SELECT value FROM records ORDER BY id")]
        self.assertEqual(values, ["before"])

    def test_restore_replaces_database(self):
        backup = self.root / "backup.db"
        create_backup(self.db, backup)
        with sqlite3.connect(self.db) as conn:
            conn.execute("UPDATE records SET value='changed'")
        result = restore_backup(backup, self.db)
        self.assertEqual(result["integrity_check"], "ok")
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute("SELECT value FROM records").fetchone()[0], "before")

    def test_wrong_expected_hash_refused_and_live_db_preserved(self):
        backup = self.root / "backup.db"
        create_backup(self.db, backup)
        with self.assertRaises(RecoveryError):
            restore_backup(backup, self.db, "0" * 64)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute("SELECT value FROM records").fetchone()[0], "before")

    def test_manifest_tampering_detected(self):
        backup = self.root / "backup.db"
        create_backup(self.db, backup)
        manifest = Path(str(backup) + ".manifest.json")
        data = json.loads(manifest.read_text())
        data["sha256"] = "f" * 64
        manifest.write_text(json.dumps(data))
        with self.assertRaises(RecoveryError):
            verify_backup(backup)

    def test_corrupt_backup_refused(self):
        backup = self.root / "corrupt.db"
        backup.write_bytes(b"not sqlite")
        with self.assertRaises(RecoveryError):
            verify_backup(backup)

    def test_active_wal_sidecar_blocks_restore(self):
        backup = self.root / "backup.db"
        create_backup(self.db, backup)
        Path(str(self.db) + "-wal").write_bytes(b"active")
        with self.assertRaises(RecoveryError):
            restore_backup(backup, self.db)

    def test_existing_backup_is_not_overwritten(self):
        backup = self.root / "backup.db"
        backup.write_text("keep")
        with self.assertRaises(RecoveryError):
            create_backup(self.db, backup)
        self.assertEqual(backup.read_text(), "keep")

    def test_backup_cannot_overwrite_source(self):
        with self.assertRaises(RecoveryError):
            create_backup(self.db, self.db)

    def test_restore_requires_distinct_paths(self):
        with self.assertRaises(RecoveryError):
            restore_backup(self.db, self.db)

    def test_missing_database_refused(self):
        with self.assertRaises(RecoveryError):
            create_backup(self.root / "missing.db", self.root / "backup.db")

    def test_backup_has_no_temp_file_left_behind(self):
        backup = self.root / "backup.db"
        create_backup(self.db, backup)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),
                         ["backup.db", "backup.db.manifest.json", "live.db"])


class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = self.root / "live.db"
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE t(value TEXT)")
            conn.execute("INSERT INTO t VALUES ('safe')")

    def tearDown(self):
        self.tmp.cleanup()

    def test_retention_keeps_newest_and_removes_verified_old_pairs(self):
        from recovery import prune_backups
        paths = []
        for i in range(3):
            path = self.root / f"backup-{i}.db"
            create_backup(self.db, path)
            os.utime(path, (1000 + i, 1000 + i))
            os.utime(Path(str(path) + ".manifest.json"), (1000 + i, 1000 + i))
            paths.append(path)
        result = prune_backups(self.root, keep=1, older_than_days=1)
        self.assertEqual(len(result["removed"]), 2)
        self.assertTrue(paths[-1].exists())
        self.assertFalse(paths[0].exists())

    def test_retention_never_deletes_unverified_or_unpaired_files(self):
        from recovery import prune_backups
        bad = self.root / "bad.db"
        bad.write_bytes(b"not sqlite")
        orphan = self.root / "orphan.db.manifest.json"
        orphan.write_text("{}")
        result = prune_backups(self.root, keep=1, older_than_days=1)
        self.assertEqual(result["removed"], [])
        self.assertTrue(bad.exists())
        self.assertTrue(orphan.exists())
        self.assertEqual(len(result["skipped_unverified"]), 1)

    def test_retention_requires_positive_keep(self):
        from recovery import prune_backups
        with self.assertRaises(RecoveryError):
            prune_backups(self.root, keep=0)

    def test_manifest_filename_mismatch_is_rejected(self):
        backup = self.root / "backup.db"
        create_backup(self.db, backup)
        manifest_path = Path(str(backup) + ".manifest.json")
        manifest = json.loads(manifest_path.read_text())
        manifest["backup_name"] = "other.db"
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(RecoveryError):
            verify_backup(backup)

    def test_manifestless_sqlite_file_is_not_accepted_as_managed_backup(self):
        backup = self.root / "plain.db"
        with sqlite3.connect(backup) as conn:
            conn.execute("CREATE TABLE safe(value TEXT)")
        with self.assertRaises(RecoveryError):
            verify_backup(backup)

    def test_existing_orphan_manifest_is_not_overwritten(self):
        backup = self.root / "new.db"
        manifest = Path(str(backup) + ".manifest.json")
        manifest.write_text("preserve")
        with self.assertRaises(RecoveryError):
            create_backup(self.db, backup)
        self.assertEqual(manifest.read_text(), "preserve")


if __name__ == "__main__":
    unittest.main()
