# check-image-update

Tells you when Google has released a newer sGTM image than the one you pinned.

It compares your pinned version or digest with the digest behind Google's `:stable` tag.
It needs no login. It only reads from the registry, and it never deploys anything.

This is the same small tool in Python and in Go. Use the one that fits your setup.

> **Starting point, not actively maintained.**
> Last checked on 2026-12-19 with Python 3.12 and Go 1.27.

## Python

There is nothing to install.

```sh
python3 python/check_image_update.py 4.10.0
```

## Go

```sh
cd go
go build -o check-image-update .
./check-image-update 4.10.0
```

Build it first. With `go run`, you get exit code 1 for every problem, also when the check itself failed.

## What it tells you

| Exit code | Meaning |
|---|---|
| 0 | You have pinned the stable image. |
| 1 | An update is available. The output names the version to pin. |
| 2 | The check failed, for example because the registry did not answer. |

With an older version, the output looks like this:

```
Update available: 4.9.0 is pinned, stable is 4.10.0.
Stable digest: sha256:c461b05fd59bb43617c275fac87e04cce8aa4b3132ebe1e7953abad0576e7396
```

## Run it on a schedule

Read the version from the file you deploy, so the check always follows your pin.
For the Docker Compose example, run this in the root of the repository:

```sh
version=$(sed -n 's/^x-image:.*gtm-cloud-image://p' deploy/docker-compose/compose.yaml)
python3 tools/check-image-update/python/check_image_update.py "$version"
```

If there is an update, read the [release notes](https://developers.google.com/tag-platform/tag-manager/server-side/release-notes).
Then change the pinned version, commit it and deploy. The README of each example in `deploy/` says how.

## Tests

The tests use a fake registry, so they need no network.

```sh
(cd python && python3 -m unittest)
(cd go && go test ./...)
```
