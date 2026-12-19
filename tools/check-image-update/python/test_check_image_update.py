"""Tests for check_image_update.py. They use a fake registry, so they need no network."""

import contextlib
import io
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import check_image_update

OLD_DIGEST = "sha256:" + "a" * 64
NEW_DIGEST = "sha256:" + "b" * 64
DIGESTS = {"4.9.0": OLD_DIGEST, "4.10.0": NEW_DIGEST, "stable": NEW_DIGEST}
TAG_LIST = {
    "name": "cloud-tagging-10302018/gtm-cloud-image",
    "tags": ["4.10.0", "4.9.0", "latest", "stable"],
    "manifest": {
        OLD_DIGEST: {"tag": ["4.9.0"], "timeUploadedMs": "1"},
        NEW_DIGEST: {"tag": ["4.10.0", "latest", "stable"], "timeUploadedMs": "2"},
    },
}


class FakeRegistry(BaseHTTPRequestHandler):
    """Answers like gcr.io. Version 4.10.0 is stable, 4.9.0 is older."""

    def do_HEAD(self):
        digest = DIGESTS.get(self.path.removeprefix("/manifests/"))
        accepted = "application/vnd.docker.distribution.manifest.v2+json"
        if digest and accepted in self.headers.get("Accept", ""):
            self.send_response(200)
            self.send_header("Docker-Content-Digest", digest)
        else:
            self.send_response(404)
        self.end_headers()

    def do_GET(self):
        tag_list = self.server.tag_list if self.path == "/tags/list" else None
        self.send_response(200 if tag_list else 404)
        self.end_headers()
        self.wfile.write(json.dumps(tag_list).encode())

    def log_message(self, *args):
        pass


class CheckImageUpdateTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeRegistry)
        self.server.tag_list = TAG_LIST
        threading.Thread(
            target=self.server.serve_forever, args=[0.01], daemon=True
        ).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.use_registry(f"http://127.0.0.1:{self.server.server_port}")

    def use_registry(self, url):
        patcher = mock.patch.object(check_image_update, "REGISTRY", url)
        patcher.start()
        self.addCleanup(patcher.stop)

    def check(self, pinned):
        """Runs the tool and returns its exit code, standard output and standard error."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_image_update.main([pinned])
        return code, out.getvalue(), err.getvalue()

    def test_stable_version_exits_0(self):
        code, out, _ = self.check("4.10.0")
        self.assertEqual(code, 0)
        self.assertIn("4.10.0", out)

    def test_stable_digest_exits_0(self):
        code, _, _ = self.check(NEW_DIGEST)
        self.assertEqual(code, 0)

    def test_older_version_exits_1_and_names_the_version_to_pin(self):
        code, out, _ = self.check("4.9.0")
        self.assertEqual(code, 1)
        self.assertIn("4.9.0", out)
        self.assertIn("4.10.0", out)
        self.assertIn(NEW_DIGEST, out)

    def test_older_digest_exits_1(self):
        code, out, _ = self.check(OLD_DIGEST)
        self.assertEqual(code, 1)
        self.assertIn("4.10.0", out)

    def test_update_is_reported_when_the_version_name_is_unknown(self):
        self.server.tag_list = None
        code, out, _ = self.check("4.9.0")
        self.assertEqual(code, 1)
        self.assertIn(NEW_DIGEST, out)

    def test_unknown_version_exits_2(self):
        code, _, err = self.check("9.9.9")
        self.assertEqual(code, 2)
        self.assertIn("9.9.9", err)

    def test_unreachable_registry_exits_2(self):
        self.use_registry("http://127.0.0.1:1")
        code, out, err = self.check("4.10.0")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertNotEqual(err, "")

    def test_moving_tags_are_not_a_pin(self):
        for tag in ("stable", "latest", "4"):
            with self.subTest(tag=tag):
                code, _, err = self.check(tag)
                self.assertEqual(code, 2)
                self.assertIn(tag, err)


if __name__ == "__main__":
    unittest.main()
