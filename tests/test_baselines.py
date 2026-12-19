import tempfile, unittest, sqlite3
from contextlib import closing
from pathlib import Path
from construct_intelligence.baselines import BaselineStore

class BaselineTests(unittest.TestCase):
    def test_append_only_revisions_and_hashes(self):
        with tempfile.TemporaryDirectory() as d:
            store=BaselineStore(Path(d)/'b.sqlite')
            a=store.create_revision('ORG1','P1',{'budget':'100','currency':'EGP'})
            b=store.create_revision('ORG1','P1',{'budget':'120','currency':'EGP'})
            self.assertEqual((a['revision'],b['revision']),(1,2))
            hist=store.history('ORG1','P1'); self.assertEqual(len(hist),2); self.assertTrue(all(x['hash_valid'] for x in hist))
    def test_legacy_baseline_database_migrates_without_losing_history(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'legacy.sqlite'
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE baseline_revisions (id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL, revision INTEGER NOT NULL, captured_at TEXT NOT NULL, payload_json TEXT NOT NULL, sha256 TEXT NOT NULL, UNIQUE(project_id, revision))")
                db.execute("CREATE TRIGGER baseline_no_update BEFORE UPDATE ON baseline_revisions BEGIN SELECT RAISE(ABORT, 'baseline revisions are immutable'); END")
                db.execute("CREATE TRIGGER baseline_no_delete BEFORE DELETE ON baseline_revisions BEGIN SELECT RAISE(ABORT, 'baseline revisions are immutable'); END")
                import hashlib, json
                payload=json.dumps({'budget':'10'},sort_keys=True,separators=(',',':'))
                db.execute("INSERT INTO baseline_revisions(project_id,revision,captured_at,payload_json,sha256) VALUES(?,?,?,?,?)",('OLD-P',1,'2026-01-01T00:00:00+00:00',payload,hashlib.sha256(payload.encode()).hexdigest()))
            store=BaselineStore(path)
            self.assertEqual(store.history('NEW-ORG','OLD-P'),[])
            store.create_revision('NEW-ORG','NEW-P',{'budget':'20'})
            self.assertEqual(len(store.history('NEW-ORG','NEW-P')),1)
            with closing(sqlite3.connect(path)) as db, db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM baseline_revisions WHERE project_id='OLD-P'").fetchone()[0],1)

    def test_history_is_scoped_to_organization(self):
        with tempfile.TemporaryDirectory() as d:
            store=BaselineStore(Path(d)/'b.sqlite')
            store.create_revision('ORG-A','P1',{'budget':'100'})
            self.assertEqual(len(store.history('ORG-A','P1')),1)
            self.assertEqual(store.history('ORG-B','P1'),[])

    def test_empty_payload_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): BaselineStore(Path(d)/'b.sqlite').create_revision('ORG','P',{})

    def test_database_rejects_update_and_delete(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'b.sqlite'; store=BaselineStore(path)
            store.create_revision('ORG', 'P', {'budget':'10'})
            with closing(sqlite3.connect(path)) as db, db:
                with self.assertRaises(sqlite3.IntegrityError): db.execute("UPDATE baseline_revisions SET payload_json='{}'")
                with self.assertRaises(sqlite3.IntegrityError): db.execute("DELETE FROM baseline_revisions")

if __name__=='__main__': unittest.main()
