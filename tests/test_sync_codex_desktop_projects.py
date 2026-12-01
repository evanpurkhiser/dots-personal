"""Run with: uv run --with websockets python -m unittest discover -s tests"""

import importlib.machinery
import importlib.util
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "common/platform-osx/bash/bin/sync-codex-desktop-projects"
)
loader = importlib.machinery.SourceFileLoader("sync_projects", str(SCRIPT))
spec = importlib.util.spec_from_loader(loader.name, loader)
sync = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = sync
loader.exec_module(sync)

HOST = "remote-control:env_current"
EXISTING = {
    "id": "desktop-id",
    "hostId": HOST,
    "remotePath": "/workspace/one",
    "label": "Custom label",
}
PROJECTS = [
    sync.Project("One", "/workspace/one"),
    sync.Project("Two", "/workspace/two"),
]


class SyncTests(unittest.TestCase):
    def test_preserves_existing_labels_ids_and_other_hosts(self):
        old = {**EXISTING, "hostId": "remote-control:env_old"}
        entries = [old, EXISTING]
        merged = sync.merge_projects(entries, HOST, PROJECTS)
        self.assertEqual(merged[:2], entries)
        self.assertEqual(merged[2]["remotePath"], "/workspace/two")
        self.assertNotEqual(merged[2]["id"], "desktop-id")
        self.assertEqual(sync.merge_projects(merged, HOST, PROJECTS), merged)
        self.assertEqual(len(entries), 2)

    def test_deduplicates_roots_across_remote_projects(self):
        projects = [
            sync.Project("One", "/workspace/one/"),
            sync.Project("Alias", "/workspace/one"),
        ]
        self.assertEqual(sync.merge_projects([EXISTING], HOST, projects), [EXISTING])
        self.assertEqual(len(sync.merge_projects([], HOST, projects)), 1)

    def database(self, directory):
        state = Path(directory) / "state.sqlite"
        with sqlite3.connect(state) as connection:
            connection.execute(
                "CREATE TABLE settings (scope TEXT, key TEXT, value TEXT, PRIMARY KEY(scope,key))"
            )
            connection.executemany(
                "INSERT INTO settings VALUES (?,?,?)",
                [
                    ("global", "remote-projects", json.dumps([EXISTING])),
                    ("global", "unrelated", "unchanged"),
                ],
            )
        return state

    def test_backup_and_transaction_preserve_unrelated_state(self):
        with tempfile.TemporaryDirectory() as directory:
            state = self.database(directory)
            with (
                patch.object(sync, "ensure_terminal"),
                patch.object(sync, "ensure_closed"),
                patch.object(sync, "desktop_running", return_value=False),
            ):
                sync.apply(state, Path("/Applications/Test.app"), HOST, PROJECTS)
            backups = list(Path(directory).glob("*.backup-*"))
            self.assertEqual(len(backups), 1)
            with sqlite3.connect(backups[0]) as connection:
                self.assertEqual(sync.read_registrations(connection), [EXISTING])
            with sqlite3.connect(state) as connection:
                self.assertEqual(len(sync.read_registrations(connection)), 2)
                self.assertEqual(
                    connection.execute(
                        "SELECT value FROM settings WHERE key='unrelated'"
                    ).fetchone(),
                    ("unchanged",),
                )

    def test_recognizes_connected_host_without_projects(self):
        with sqlite3.connect(":memory:") as connection:
            connection.execute(
                "CREATE TABLE settings (scope TEXT, key TEXT, value TEXT)"
            )
            connection.execute(
                "INSERT INTO settings VALUES (?,?,?)",
                (
                    "global",
                    "electron-account-remote-preference:selected-remote-host-id:account",
                    json.dumps(HOST),
                ),
            )
            sync.ensure_known_host(connection, HOST, [])
            with self.assertRaises(sync.Error):
                sync.ensure_known_host(connection, "remote-control:env_other", [])

    def test_quit_failure_never_writes_and_attempts_relaunch(self):
        with tempfile.TemporaryDirectory() as directory:
            state = self.database(directory)
            before = state.read_bytes()
            with (
                patch.object(sync, "ensure_terminal"),
                patch.object(sync, "desktop_running", return_value=True),
                patch.object(
                    sync, "ensure_closed", side_effect=sync.Error("still open")
                ),
                patch.object(sync.time, "monotonic", side_effect=[0, 100]),
                patch.object(sync.subprocess, "run") as run,
            ):
                with self.assertRaises(sync.Error):
                    sync.apply(state, Path("/Applications/Test.app"), HOST, PROJECTS)
                self.assertEqual(
                    run.call_args.args[0], ["open", "/Applications/Test.app"]
                )
            self.assertEqual(state.read_bytes(), before)
            self.assertEqual(list(Path(directory).glob("*.backup-*")), [])


if __name__ == "__main__":
    unittest.main()
