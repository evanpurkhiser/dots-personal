"""Run with: uv run --python 3.14 python -m unittest discover -s tests"""

import json
import runpy
import shutil
import sqlite3
import sys
import tempfile
import tomllib
import unittest
from contextlib import closing
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "common/platform-osx/bash/bin/merge-codex-homes"
)
merge = runpy.run_path(str(SCRIPT))


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source, self.target, self.stage = [
            self.root / name for name in ("source", "target", "stage")
        ]
        for path in (self.source, self.target, self.stage):
            path.mkdir()

    def database(self, root, thread_id):
        with closing(sqlite3.connect(root / "state.sqlite")) as db, db:
            db.executescript("""
                CREATE TABLE _sqlx_migrations (version INTEGER PRIMARY KEY, checksum BLOB);
                INSERT INTO _sqlx_migrations VALUES (1, x'1234');
                CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT);
            """)
            db.execute(
                "INSERT INTO threads VALUES (?,?)",
                (thread_id, str(root / "sessions/thread.jsonl")),
            )

    def test_merges_threads_and_relocates_rollouts(self):
        self.database(self.source, "old")
        self.database(self.target, "current")
        shutil.copy2(self.target / "state.sqlite", self.stage / "state.sqlite")
        merge["merge_database"](
            self.source, self.target, self.stage, "state.sqlite", ("threads",)
        )
        with closing(sqlite3.connect(self.stage / "state.sqlite")) as db:
            self.assertEqual(
                db.execute(
                    "SELECT id,rollout_path FROM threads ORDER BY id"
                ).fetchall(),
                [
                    ("current", str(self.target / "sessions/thread.jsonl")),
                    ("old", str(self.target / "sessions/thread.jsonl")),
                ],
            )
        with closing(sqlite3.connect(self.target / "state.sqlite")) as db:
            self.assertEqual(
                db.execute("SELECT id FROM threads").fetchall(), [("current",)]
            )

    def test_rejects_conflicting_threads(self):
        self.database(self.source, "same")
        self.database(self.stage, "same")
        with self.assertRaises(sqlite3.IntegrityError):
            merge["merge_database"](
                self.source, self.target, self.stage, "state.sqlite", ("threads",)
            )

    def test_rejects_schema_mismatch(self):
        self.database(self.source, "old")
        self.database(self.stage, "current")
        with closing(sqlite3.connect(self.stage / "state.sqlite")) as db:
            db.execute("ALTER TABLE threads ADD COLUMN extra TEXT")
        with self.assertRaisesRegex(RuntimeError, "Schema mismatch"):
            merge["merge_database"](
                self.source, self.target, self.stage, "state.sqlite", ("threads",)
            )

    def test_config_preserves_target_values_and_original_worktrees(self):
        (self.source / "config.toml").write_text(
            'model = "old"\n[paths]\nasset = '
            + json.dumps(str(self.source / "attachments/a"))
            + "\nworktree = "
            + json.dumps(str(self.source / "worktrees/a"))
            + "\n"
        )
        target = self.stage / "config.toml"
        target.write_text('model = "current"\n')
        merge["config_merge"](self.source, target, self.target)
        config = tomllib.loads(target.read_text())
        self.assertEqual(config["model"], "current")
        self.assertEqual(config["paths"]["asset"], str(self.target / "attachments/a"))
        self.assertEqual(config["paths"]["worktree"], str(self.source / "worktrees/a"))

    def test_asset_conflicts_preserve_customizations(self):
        source, target = self.source / "asset", self.stage / "asset"
        source.write_text("old")
        target.write_text("current")
        merge["copy_assets"](source, target, "skills")
        self.assertEqual(target.read_text(), "current")
        with self.assertRaisesRegex(RuntimeError, "Conflicting sessions"):
            merge["copy_assets"](source, target, "sessions")

    def test_desktop_paths_retain_worktree_locations(self):
        value = json.dumps(
            [str(self.source / "worktrees/one"), str(self.source / "sessions/one")]
        )
        self.assertEqual(
            json.loads(merge["desktop_paths"](value, self.source, self.target)),
            [str(self.source / "worktrees/one"), str(self.target / "sessions/one")],
        )

    @unittest.skipUnless(sys.platform == "darwin", "renamex_np requires macOS")
    def test_atomic_publish_and_rollback(self):
        (self.target / "value").write_text("current")
        (self.stage / "value").write_text("merged")
        merge["swap"](self.target, self.stage)
        self.assertEqual((self.target / "value").read_text(), "merged")
        self.assertEqual((self.stage / "value").read_text(), "current")
        merge["swap"](self.target, self.stage)
        self.assertEqual((self.target / "value").read_text(), "current")


if __name__ == "__main__":
    unittest.main()
