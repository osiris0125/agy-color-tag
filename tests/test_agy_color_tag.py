import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import agy_color_tag as act  # noqa: E402


class MockConversationServer:
    def __init__(self, conversations, expected_csrf="test-token"):
        self.conversations = [json.loads(json.dumps(c)) for c in conversations]
        self.expected_csrf = expected_csrf
        self.updates = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.headers.get("x-antigravity-csrf-token") != outer.expected_csrf:
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b'{"error":"bad csrf"}')
                    return
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                if self.path.endswith("/ListConversations"):
                    proj = body.get("projectId")
                    inc_arch = bool(body.get("includeArchived"))
                    items = [
                        c
                        for c in outer.conversations
                        if (not proj or c.get("metadata", {}).get("projectId") == proj)
                        and (inc_arch or not c.get("annotations", {}).get("archived"))
                    ]
                    payload = {"conversations": items, "nextPageToken": ""}
                elif self.path.endswith("/UpdateConversation"):
                    cid = body.get("conversationId")
                    new_title = body.get("annotations", {}).get("title")
                    outer.updates.append((cid, new_title))
                    target = next((c for c in outer.conversations if c["id"] == cid), None)
                    if target is None:
                        self.send_response(404)
                        self.end_headers()
                        return
                    target.setdefault("annotations", {})["title"] = new_title
                    payload = {"conversation": target}
                else:
                    self.send_response(404)
                    self.end_headers()
                    return

                data = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, format, *args):
                return

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addr = f"127.0.0.1:{self.server.server_port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()


SAMPLE_CONVS = [
    {
        "id": "conv-1",
        "metadata": {"projectId": "proj-a"},
        "annotations": {"title": "Build API"},
        "state": {"summary": "Build API"},
    },
    {
        "id": "conv-2",
        "metadata": {"projectId": "proj-a"},
        "annotations": {"title": "🟣 Already Tagged"},
        "state": {"summary": "Already Tagged"},
    },
    {
        "id": "conv-3",
        "metadata": {"projectId": "proj-b"},
        "annotations": {},
        "state": {"summary": "新增中文對話測試"},
    },
    {
        "id": "conv-4",
        "metadata": {"projectId": "proj-b"},
        "annotations": {"title": "Archived Chat", "archived": True},
        "state": {"summary": "Archived Chat"},
    },
]


class TestAgyColorTag(unittest.TestCase):
    def test_plan_assigns_unique_colors_and_skips_tagged(self):
        cfg = {"projects": {"proj-a": "🟣"}, "palette": ["🟣", "🟢", "🔵"], "labels": {}}
        planned, changed = act.plan_tag_updates(SAMPLE_CONVS[:3], cfg)
        self.assertTrue(changed)
        self.assertEqual(cfg["projects"]["proj-b"], "🟢")
        self.assertEqual(len(planned), 2)
        self.assertEqual(planned[0]["newTitle"], "🟣 Build API")
        self.assertEqual(planned[1]["newTitle"], "🟢 新增中文對話測試")

    def test_recolor_replaces_existing_prefix(self):
        cfg = {"projects": {"proj-a": "🔵"}, "palette": ["🟣", "🟢", "🔵"], "labels": {}}
        planned, changed = act.plan_tag_updates([SAMPLE_CONVS[1]], cfg, force_recolor=True)
        self.assertFalse(changed)
        self.assertEqual(len(planned), 1)
        self.assertEqual(planned[0]["newTitle"], "🔵 Already Tagged")

    def test_end_to_end_dry_run_tag_and_revert(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "color_map.json"
            backup_dir = Path(td) / "backups"
            with MockConversationServer(SAMPLE_CONVS) as srv:
                env = {
                    "ANTIGRAVITY_LS_ADDRESS": srv.addr,
                    "ANTIGRAVITY_CSRF_TOKEN": srv.expected_csrf,
                }
                with mock.patch.dict(os.environ, env, clear=False):
                    # Dry run writes nothing
                    rc = act.main(["--config", str(cfg_path), "tag", "--dry-run", "--json"])
                    self.assertEqual(rc, 0)
                    self.assertEqual(srv.updates, [])
                    self.assertFalse(cfg_path.exists())

                    # Real tag updates 2 untagged non-archived conversations and saves backup + config
                    rc = act.main(["--config", str(cfg_path), "tag", "--backup-dir", str(backup_dir)])
                    self.assertEqual(rc, 0)
                    self.assertEqual(len(srv.updates), 2)
                    self.assertTrue(cfg_path.is_file())
                    backups = list(backup_dir.glob("titles_*.json"))
                    self.assertEqual(len(backups), 1)

                    # Re-running is idempotent (0 new updates) and --quiet returns cleanly
                    srv.updates.clear()
                    rc = act.main(["--config", str(cfg_path), "tag", "--backup-dir", str(backup_dir), "--quiet"])
                    self.assertEqual(rc, 0)
                    self.assertEqual(srv.updates, [])

                    # Set custom color + recolor project A only
                    rc = act.main(["--config", str(cfg_path), "set-color", "proj-a", "🟠", "--label", "Alpha"])
                    self.assertEqual(rc, 0)
                    rc = act.main(
                        ["--config", str(cfg_path), "tag", "--project", "proj-a", "--recolor", "--no-backup"]
                    )
                    self.assertEqual(rc, 0)
                    self.assertEqual(
                        [t for _, t in srv.updates],
                        ["🟠 Build API", "🟠 Already Tagged"],
                    )

                    # Revert restores original titles from backup
                    srv.updates.clear()
                    rc = act.main(["--config", str(cfg_path), "revert", "--backup", str(backups[0])])
                    self.assertEqual(rc, 0)
                    by_id = dict(srv.updates)
                    self.assertEqual(by_id["conv-1"], "Build API")
                    self.assertEqual(by_id["conv-2"], "🟣 Already Tagged")
                    self.assertEqual(by_id["conv-3"], "")

    def test_missing_env_returns_nonzero(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            rc = act.main(["list"])
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
