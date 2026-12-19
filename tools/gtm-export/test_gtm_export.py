"""Tests for gtm_export.py. They use a fake Tag Manager API, so they need no network and no login."""

import contextlib
import io
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import pairwise
from pathlib import Path
from unittest import mock

from google.auth.credentials import AnonymousCredentials
from google.auth.exceptions import DefaultCredentialsError

import gtm_export

CONTAINER = "accounts/1/containers/2"

# A tag as the API returns it, and the file it must become.
TAG = {
    "path": "accounts/1/containers/2/workspaces/7/tags/12",
    "accountId": "1",
    "containerId": "2",
    "workspaceId": "7",
    "tagId": "12",
    "name": "GA4 Käufe",
    "type": "sgtmgaaw",
    "parameter": [
        {"type": "boolean", "key": "redactVisitorIp", "value": "false"},
        {"type": "template", "key": "epToIncludeDropdown", "value": "all"},
    ],
    "fingerprint": "1766102400000",
    "firingTriggerId": ["9"],
    "tagFiringOption": "oncePerEvent",
    "tagManagerUrl": "https://tagmanager.google.com/#/container/accounts/1/containers/2/workspaces/7/tags/12",
}
TAG_FILE = """\
{
  "accountId": "1",
  "containerId": "2",
  "firingTriggerId": [
    "9"
  ],
  "name": "GA4 Käufe",
  "parameter": [
    {
      "key": "redactVisitorIp",
      "type": "boolean",
      "value": "false"
    },
    {
      "key": "epToIncludeDropdown",
      "type": "template",
      "value": "all"
    }
  ],
  "tagFiringOption": "oncePerEvent",
  "tagId": "12",
  "type": "sgtmgaaw"
}
"""
TEMPLATE_CODE = '___INFO___\n\n{\n  "type": "TAG"\n}\n\n___NOTES___\n'


def workspace(number, name):
    return {
        "path": f"{CONTAINER}/workspaces/{number}",
        "workspaceId": number,
        "name": name,
    }


def api_responses():
    """Returns every response of the fake API by request path. An empty list is an empty object."""
    return {
        f"/{CONTAINER}": {
            "features": {
                "supportTags": True,
                "supportTriggers": True,
                "supportVariables": True,
                "supportClients": True,
                "supportTemplates": True,
                "supportTransformations": True,
            }
        },
        f"/{CONTAINER}/workspaces": {
            "workspace": [
                workspace("7", "Default Workspace"),
                workspace("8", "Redesign"),
            ]
        },
        f"/{CONTAINER}/workspaces/7/tags": {"tag": [TAG]},
        f"/{CONTAINER}/workspaces/7/triggers": {"trigger": [{"triggerId": "9"}]},
        f"/{CONTAINER}/workspaces/7/variables": {"variable": [{"variableId": "4"}]},
        f"/{CONTAINER}/workspaces/7/clients": {"client": [{"clientId": "1"}]},
        f"/{CONTAINER}/workspaces/7/templates": {
            "template": [
                {"templateId": "3", "name": "My tag", "templateData": TEMPLATE_CODE}
            ]
        },
        f"/{CONTAINER}/workspaces/7/transformations": {
            "transformation": [{"transformationId": "5"}]
        },
        f"/{CONTAINER}/workspaces/8/tags": {"tag": [{"tagId": "13"}]},
        f"/{CONTAINER}/workspaces/8/triggers": {},
        f"/{CONTAINER}/workspaces/8/variables": {},
        f"/{CONTAINER}/workspaces/8/clients": {},
        f"/{CONTAINER}/workspaces/8/templates": {},
        f"/{CONTAINER}/workspaces/8/transformations": {},
    }


class FakeTagManager(BaseHTTPRequestHandler):
    """Allows GET only, like the read-only scope."""

    def do_GET(self):
        self.server.request_times.append(self.server.clock)
        response = self.server.responses.get(self.path)
        self.send_response(403 if response is None else 200)
        self.end_headers()
        if response is None:
            response = {
                "error": {"code": 403, "message": "No access to this container."}
            }
        self.wfile.write(json.dumps(response).encode())

    def log_message(self, *args):
        pass


class GtmExportTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeTagManager)
        self.server.responses = api_responses()
        self.server.clock = 0
        self.server.request_times = []
        threading.Thread(
            target=self.server.serve_forever, args=[0.01], daemon=True
        ).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

        self.patch(gtm_export, "API", f"http://127.0.0.1:{self.server.server_port}")
        self.patch(gtm_export.time, "sleep", self.advance_clock)
        self.login = self.patch(
            gtm_export.google.auth,
            "default",
            mock.Mock(return_value=(AnonymousCredentials(), None)),
        )

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.output = Path(folder.name) / "export"

    def patch(self, target, name, replacement):
        patcher = mock.patch.object(target, name, replacement)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def advance_clock(self, seconds):
        self.server.clock += seconds

    def export(self, *arguments):
        """Runs the tool and returns its exit code and standard error."""
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = gtm_export.main(
                [CONTAINER, "--output", str(self.output), *arguments]
            )
        return code, err.getvalue()

    def write(self, name, text="old"):
        path = self.output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def files(self):
        return {
            path.relative_to(self.output).as_posix(): path.read_bytes().decode("utf-8")
            for path in self.output.rglob("*")
            if path.is_file()
        }

    def test_writes_one_json_file_per_entity(self):
        code, _ = self.export()
        self.assertEqual(code, 0)
        self.assertEqual(
            set(self.files()),
            {
                "tags/12.json",
                "triggers/9.json",
                "variables/4.json",
                "clients/1.json",
                "templates/3.json",
                "templates/3.tpl",
                "transformations/5.json",
            },
        )

    def test_skips_types_that_the_container_does_not_have(self):
        # A web container has no clients and no transformations.
        features = self.server.responses[f"/{CONTAINER}"]["features"]
        features["supportClients"] = False
        del features["supportTransformations"]
        del self.server.responses[f"/{CONTAINER}/workspaces/7/clients"]
        del self.server.responses[f"/{CONTAINER}/workspaces/7/transformations"]
        code, err = self.export()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            set(self.files()),
            {
                "tags/12.json",
                "triggers/9.json",
                "variables/4.json",
                "templates/3.json",
                "templates/3.tpl",
            },
        )

    def test_json_has_sorted_keys_and_no_volatile_fields(self):
        self.export()
        self.assertEqual(self.files()["tags/12.json"], TAG_FILE)

    def test_template_code_keeps_its_lines(self):
        self.export()
        self.assertEqual(self.files()["templates/3.tpl"], TEMPLATE_CODE)
        self.assertNotIn("___INFO___", self.files()["templates/3.json"])

    def test_reads_every_page(self):
        tags = f"/{CONTAINER}/workspaces/7/tags"
        self.server.responses[tags] = {"tag": [TAG], "nextPageToken": "page2"}
        self.server.responses[f"{tags}?pageToken=page2"] = {"tag": [{"tagId": "14"}]}
        self.export()
        self.assertIn("tags/12.json", self.files())
        self.assertIn("tags/14.json", self.files())

    def test_exports_the_workspace_with_the_given_name(self):
        self.export("--workspace", "Redesign")
        self.assertEqual(set(self.files()), {"tags/13.json"})

    def test_unknown_workspace_lists_the_existing_ones(self):
        code, err = self.export("--workspace", "Typo")
        self.assertEqual(code, 1)
        self.assertIn("Default Workspace", err)
        self.assertIn("Redesign", err)

    def test_removes_files_of_deleted_entities_only(self):
        self.write("tags/99.json")
        self.write("templates/98.tpl")
        self.write("templates/email.json")
        self.write("other/97.json")
        self.export()
        self.assertNotIn("tags/99.json", self.files())
        self.assertNotIn("templates/98.tpl", self.files())
        self.assertIn("templates/email.json", self.files())
        self.assertIn("other/97.json", self.files())

    def test_failed_export_changes_no_file(self):
        self.write("tags/12.json")
        self.write("tags/99.json")
        del self.server.responses[f"/{CONTAINER}/workspaces/7/transformations"]
        code, err = self.export()
        self.assertEqual(code, 1)
        self.assertIn("No access to this container.", err)
        self.assertEqual(self.files(), {"tags/12.json": "old", "tags/99.json": "old"})

    def test_missing_login_is_reported(self):
        self.login.side_effect = DefaultCredentialsError(
            "Run gcloud auth application-default login"
        )
        code, err = self.export()
        self.assertEqual(code, 1)
        self.assertIn("Run gcloud auth application-default login", err)

    def test_asks_for_read_only_access(self):
        self.export()
        self.login.assert_called_once_with(
            scopes=["https://www.googleapis.com/auth/tagmanager.readonly"]
        )

    def test_waits_4_seconds_between_requests(self):
        self.export()
        waits = [
            after - before for before, after in pairwise(self.server.request_times)
        ]
        self.assertEqual(len(waits), 7)
        self.assertGreaterEqual(min(waits), 4)

    def test_wrong_container_path_is_refused_before_any_request(self):
        with (
            self.assertRaises(SystemExit) as stop,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            gtm_export.main(["GTM-ABC123"])
        self.assertEqual(stop.exception.code, 2)
        self.assertEqual(self.server.request_times, [])


if __name__ == "__main__":
    unittest.main()
