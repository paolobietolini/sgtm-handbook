#!/usr/bin/env python3
"""Exports a Tag Manager workspace to files, so that git can show what changed.

It writes one JSON file for each tag, trigger, variable, client, template and transformation.
It skips the types that a container does not have. Web containers have no clients, for example.
It has read-only access. It never changes anything in Tag Manager.

Starting point, not actively maintained. Last checked on 2026-12-19 with Python 3.12.
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

import google.auth
import requests
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession

# https://developers.google.com/tag-platform/tag-manager/api/reference/rest
API = "https://tagmanager.googleapis.com/tagmanager/v2"

# https://developers.google.com/tag-platform/tag-manager/api/v2/authorization
READ_ONLY = "https://www.googleapis.com/auth/tagmanager.readonly"

# Google allows 0.25 requests per second for each project.
# https://developers.google.com/tag-platform/tag-manager/api/v2/limits-quotas
SECONDS_BETWEEN_REQUESTS = 4

ENTITIES = ["tag", "trigger", "variable", "client", "template", "transformation"]

# These fields only add noise to a diff. The fingerprint changes with every edit.
# The others depend on the workspace, which Tag Manager deletes when you create a version:
# https://developers.google.com/tag-platform/tag-manager/api/reference/rest/v2/accounts.containers.workspaces/create_version
VOLATILE_FIELDS = {"fingerprint", "path", "tagManagerUrl", "workspaceId"}


class ExportError(Exception):
    """The export cannot continue. The message tells the user why."""


def get(session, path, page_token=None):
    """Returns one response of the API."""
    time.sleep(SECONDS_BETWEEN_REQUESTS)
    response = session.get(f"{API}/{path}", params={"pageToken": page_token})
    if not response.ok:
        raise ExportError(f"{path} returned {response.status_code}: {response.text}")
    return response.json()


def list_all(session, path, key):
    """Returns all items of a list in the API."""
    items = []
    page_token = None
    while True:
        page = get(session, path, page_token)
        items += page.get(key, [])
        page_token = page.get("nextPageToken")
        if not page_token:
            return items


def find_workspace(session, container, name):
    """Returns the API path of the workspace with this name."""
    workspaces = list_all(session, f"{container}/workspaces", "workspace")
    for workspace in workspaces:
        if workspace["name"] == name:
            return workspace["path"]
    names = ", ".join(workspace["name"] for workspace in workspaces)
    raise ExportError(f"there is no workspace named {name}. The container has: {names}")


def supported_entities(session, container):
    """Returns the types of entities that this container can have."""
    # https://developers.google.com/tag-platform/tag-manager/api/reference/rest/v2/accounts.containers#features
    features = get(session, container)["features"]
    return [
        entity for entity in ENTITIES if features.get(f"support{entity.capitalize()}s")
    ]


def export_workspace(session, workspace, entities):
    """Returns the exported files as a dict of file name to content."""
    files = {}
    for entity in entities:
        print(f"Reading {entity}s")
        for item in list_all(session, f"{workspace}/{entity}s", entity):
            name = f"{entity}s/{item[f'{entity}Id']}"
            settings = {key: item[key] for key in item.keys() - VOLATILE_FIELDS}
            if "templateData" in settings:
                # In JSON, the code of a template would be a single long line.
                files[f"{name}.tpl"] = settings.pop("templateData")
            files[f"{name}.json"] = (
                json.dumps(settings, indent=2, sort_keys=True, ensure_ascii=False)
                + "\n"
            )
    return files


def write_files(files, output):
    """Writes the files and removes the files of entities that no longer exist."""
    for entity in ENTITIES:
        for old in output.glob(f"{entity}s/*"):
            if re.fullmatch(r"\d+\.(json|tpl)", old.name):
                old.unlink()
    for name, content in files.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")


def container_path(value):
    if not re.fullmatch(r"accounts/\d+/containers/\d+", value):
        raise argparse.ArgumentTypeError(
            f"{value} does not look like accounts/123/containers/456"
        )
    return value


def main(arguments=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "container", type=container_path, help="accounts/123/containers/456"
    )
    parser.add_argument(
        "--workspace", default="Default Workspace", help="name of the workspace"
    )
    parser.add_argument(
        "--output", type=Path, default=Path("export"), help="folder for the files"
    )
    options = parser.parse_args(arguments)

    try:
        credentials, _ = google.auth.default(scopes=[READ_ONLY])
        session = AuthorizedSession(credentials)
        workspace = find_workspace(session, options.container, options.workspace)
        # Read everything first. If a request fails, the files on disk stay as they are.
        entities = supported_entities(session, options.container)
        files = export_workspace(session, workspace, entities)
    except (ExportError, GoogleAuthError, requests.RequestException) as error:
        print(f"Export failed: {error}", file=sys.stderr)
        return 1

    write_files(files, options.output)
    print(f"Files written to {options.output}: {len(files)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
