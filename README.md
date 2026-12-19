# sgtm-handbook

Examples and small tools for running server-side Google Tag Manager (sGTM) yourself.
This is the companion repository of a blog series on running sGTM professionally.

> **Starting point, not actively maintained.**
> Every example is small, dated and pinned to fixed versions.
> Copy what you need. Check Google's docs and the current versions before you go live.

## The idea

Every deployment here runs the same Docker image from Google.
The examples show that the "how" changes. The service does not.

[SPEC.md](SPEC.md) lists what every deployment must do.
Each example does exactly those things, so you can compare them side by side.

## What is in here

| Path | What it is | Status |
|---|---|---|
| [SPEC.md](SPEC.md) | What every deployment must do | Ready |
| `deploy/docker-compose/` | Your own server or VPS, with Caddy for TLS | Planned |
| `deploy/terraform-cloudrun/` | Google Cloud Run, with Terraform or OpenTofu | Planned |
| `deploy/gcloud/` | Google Cloud Run, with a shell script | Planned |
| `tools/check-image-update/` | Tells you when Google has released a newer image. In Python and in Go. | Planned |
| `tools/gtm-export/` | Exports a Tag Manager workspace to JSON files with readable git diffs | Planned |

## How to choose

**Docker Compose** fits if you have a server, or if you do not want a cloud provider to host the tagging server.
Google notes that [the owner of the server environment may have access to your data](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide).
You look after the server and its updates.
If that server goes down, tagging stops.

**Terraform on Cloud Run** fits if you use Google Cloud and want the setup as code.
Cloud Run scales the service and restarts failed instances.

**gcloud on Cloud Run** fits if you want to see each step as a command.
It builds the same setup as the Terraform example.
Use it to learn or to test. Use Terraform for a setup you will keep.

On cost, Google estimates about 45 USD per month for each Cloud Run instance.
The Cloud Run examples keep two tagging instances running and add a load balancer.
See Google's pages on [Cloud Run cost](https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-setup-guide?provisioning=manual#cloud_run_cost)
and [load balancer pricing](https://cloud.google.com/load-balancing/pricing).

## Tested on

Nothing has been tested yet.
The date and the results go here when the examples are ready.
These are the versions they will use:

| What | Version |
|---|---|
| sGTM image | 4.10.0 |
| Terraform | 1.17.3 |
| OpenTofu | 1.13.12 |
| Google provider for Terraform | 8.12.0 |
| Caddy | 2.11.9 |
| Docker Compose | 5.8.1 |
| gcloud CLI | 596.0.1 |

## Blog series

Link to follow.

## License

[BSD 3-Clause](LICENSE).
