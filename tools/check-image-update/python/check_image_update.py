#!/usr/bin/env python3
"""Tells you when Google has released a newer sGTM image than the one you pinned.

It compares the version or digest you pinned with the digest behind the :stable tag.
It only reads from the registry. It never deploys anything.

Exit codes: 0 = up to date, 1 = update available, 2 = the check failed.

Starting point, not actively maintained. Last checked on 2026-12-19 with Python 3.12.
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.request

# Google's guide names the image and its :stable tag:
# https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#view_all_available_settings_for_the_docker_image
REGISTRY = "https://gcr.io/v2/cloud-tagging-10302018/gtm-cloud-image"

# Accept every type of manifest, so that the digest is the one Docker shows.
# https://github.com/opencontainers/distribution-spec/blob/main/spec.md#pulling-manifests
MANIFEST_TYPES = (
    "application/vnd.oci.image.index.v1+json, "
    "application/vnd.oci.image.manifest.v1+json, "
    "application/vnd.docker.distribution.manifest.list.v2+json, "
    "application/vnd.docker.distribution.manifest.v2+json"
)

VERSION = re.compile(r"\d+\.\d+\.\d+")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


def call(method, path, headers):
    request = urllib.request.Request(REGISTRY + path, headers=headers, method=method)
    return urllib.request.urlopen(request, timeout=30)


def get_digest(tag):
    """Returns the digest that a tag points to."""
    try:
        with call("HEAD", f"/manifests/{tag}", {"Accept": MANIFEST_TYPES}) as response:
            digest = response.headers["Docker-Content-Digest"]
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise LookupError(f"{tag} is not in the registry") from error
        raise
    if not digest:
        raise LookupError(f"the registry returned no digest for {tag}")
    return digest


def get_version(digest):
    """Returns the version of a digest, or the digest if the version is unknown."""
    try:
        with call("GET", "/tags/list", {}) as response:
            # Google's registry adds "manifest" to the standard response.
            tags = json.load(response)["manifest"][digest]["tag"]
    except Exception:  # noqa: BLE001
        # The version is only a help for the reader. An error must not hide the update.
        return digest
    return next((tag for tag in tags if VERSION.fullmatch(tag)), digest)


def main(arguments=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "pinned", help="the version you pinned, such as 4.10.0, or its sha256 digest"
    )
    pinned = parser.parse_args(arguments).pinned

    try:
        if DIGEST.fullmatch(pinned):
            pinned_digest = pinned
        elif VERSION.fullmatch(pinned):
            pinned_digest = get_digest(pinned)
        else:
            raise ValueError(f"{pinned} is not a version such as 4.10.0, or a digest")
        stable_digest = get_digest("stable")
    except Exception as error:  # noqa: BLE001
        # Python exits with 1 after an unhandled error, but here 1 means "update available".
        print(f"Check failed: {error}", file=sys.stderr)
        return 2

    if pinned_digest == stable_digest:
        print(f"Up to date: {pinned} is the stable version.")
        return 0

    stable = get_version(stable_digest)
    print(f"Update available: {pinned} is pinned, stable is {stable}.")
    print(f"Stable digest: {stable_digest}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
