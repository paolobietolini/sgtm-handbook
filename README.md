# sgtm-handbook
<svg role="img" aria-label="Abstract drawing: lines run into a dark block and leave it in three bundles. One line stops short and one leaves twice." width="794" height="532" viewBox="0 0 794 532" style="display: block; fill: none; stroke-width: 5.5">
<path d="M0 28H262" stroke="#14121F"></path><path d="M0 56H262" stroke="#14121F"></path><path d="M0 84H262" stroke="#14121F"></path><path d="M0 112H262" stroke="#14121F"></path><path d="M0 140H262" stroke="#14121F"></path><path d="M0 168H262" stroke="#14121F"></path><path d="M0 196H118" stroke="#14121F"></path><path d="M0 224H262" stroke="#14121F"></path><path d="M0 252H262" stroke="#14121F"></path><path d="M0 280H262" stroke="#14121F"></path><path d="M0 308H262" stroke="#5B3FD6"></path><path d="M0 336H262" stroke="#14121F"></path><path d="M0 364H262" stroke="#14121F"></path><path d="M0 392H262" stroke="#14121F"></path><path d="M0 420H262" stroke="#14121F"></path><path d="M0 448H262" stroke="#14121F"></path><path d="M0 476H262" stroke="#14121F"></path><path d="M0 504H262" stroke="#14121F"></path><path d="M532 28H794" stroke="#14121F"></path><path d="M532 43H794" stroke="#14121F"></path><path d="M532 58H794" stroke="#14121F"></path><path d="M532 73H794" stroke="#14121F"></path><path d="M532 88H794" stroke="#14121F"></path><path d="M532 103H794" stroke="#14121F"></path><path d="M532 228.5H794" stroke="#14121F"></path><path d="M532 243.5H794" stroke="#14121F"></path><path d="M532 258.5H794" stroke="#14121F"></path><path d="M532 273.5H794" stroke="#5B3FD6"></path><path d="M532 288.5H794" stroke="#5B3FD6"></path><path d="M532 303.5H794" stroke="#14121F"></path><path d="M532 429H794" stroke="#14121F"></path><path d="M532 444H794" stroke="#14121F"></path><path d="M532 459H794" stroke="#14121F"></path><path d="M532 474H794" stroke="#14121F"></path><path d="M532 489H794" stroke="#14121F"></path><path d="M532 504H794" stroke="#14121F"></path><rect x="262" y="0" width="270" height="532" fill="#14121F"></rect><path d="M262 28H276C397 28 397 28 518 28H532" stroke="#FAFAFC"></path><path d="M262 56H276C397 56 397 43 518 43H532" stroke="#FAFAFC"></path><path d="M262 84H276C397 84 397 58 518 58H532" stroke="#FAFAFC"></path><path d="M262 112H276C397 112 397 73 518 73H532" stroke="#FAFAFC"></path><path d="M262 140H276C397 140 397 88 518 88H532" stroke="#FAFAFC"></path><path d="M262 168H276C397 168 397 103 518 103H532" stroke="#FAFAFC"></path><path d="M262 224H276C397 224 397 228.5 518 228.5H532" stroke="#FAFAFC"></path><path d="M262 252H276C397 252 397 243.5 518 243.5H532" stroke="#FAFAFC"></path><path d="M262 280H276C397 280 397 258.5 518 258.5H532" stroke="#FAFAFC"></path><path d="M262 336H276C397 336 397 303.5 518 303.5H532" stroke="#FAFAFC"></path><path d="M262 364H276C397 364 397 429 518 429H532" stroke="#FAFAFC"></path><path d="M262 392H276C397 392 397 444 518 444H532" stroke="#FAFAFC"></path><path d="M262 420H276C397 420 397 459 518 459H532" stroke="#FAFAFC"></path><path d="M262 448H276C397 448 397 474 518 474H532" stroke="#FAFAFC"></path><path d="M262 476H276C397 476 397 489 518 489H532" stroke="#FAFAFC"></path><path d="M262 504H276C397 504 397 504 518 504H532" stroke="#FAFAFC"></path><path d="M262 308H276C397 308 397 273.5 518 273.5H532" stroke="#A892FF"></path><path d="M262 308H276C397 308 397 288.5 518 288.5H532" stroke="#A892FF"></path></svg>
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

| Path | What it is |
|---|---|
| [SPEC.md](SPEC.md) | What every deployment must do |
| [deploy/docker-compose](deploy/docker-compose/README.md) | Your own server or VPS, with Caddy for TLS |
| [deploy/terraform-cloudrun](deploy/terraform-cloudrun/README.md) | Google Cloud Run, with Terraform or OpenTofu |
| [deploy/gcloud](deploy/gcloud/README.md) | Google Cloud Run, with a shell script |
| [examples/newsletter](examples/newsletter/README.md) | Validates newsletter sign-ups and deduplicates them in SQL, with an offline test |
| [tools/check-image-update](tools/check-image-update/README.md) | Tells you when Google has released a newer image. In Python and in Go. |
| [tools/gtm-export](tools/gtm-export/README.md) | Exports a Tag Manager workspace to JSON files with readable git diffs |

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

## Side by side

The numbers are the sections of [SPEC.md](SPEC.md).

| | Docker Compose | Terraform | gcloud |
|---|---|---|---|
| 1. Image version is in | `compose.yaml` | `variables.tf` | `deploy.sh` |
| 2. Tagging instances | 1 | 2 to 10 | 2 to 10 |
| 2. Preview instances | 1 | 0 or 1 | 0 or 1 |
| 3. Your settings go in | `.env` | `terraform.tfvars` | `.env` |
| 5. After a failed health check | Container is marked as unhealthy | Instance restarts | Instance restarts |
| 6. TLS for the tagging service | Caddy | Google load balancer | Google load balancer |
| 6. Host name of the preview service | Your own, through Caddy | `run.app` URL | `run.app` URL |
| 7. CPU for each instance | 1 | 1 | 1 |
| 8. Request timeout | None | 60 seconds | 60 seconds |

## Tested on

**Tested on 2026-12-19, and again in part on 2026-12-23.**
The Terraform and gcloud examples have run in a real Google Cloud project, and Docker Compose on a real server. Nothing here has handled live traffic.

| What | How it was checked |
|---|---|
| Docker Compose | It ran on one machine with a real container and test certificates. It also ran on a real server with a real domain, behind a Caddy that was already there. Both services passed the health check over HTTPS, and preview mode worked on the server. |
| Terraform | It ran on Cloud Run with a real container and a real domain. Both services passed the health check, the tagging service over HTTPS with a Google certificate. `terraform destroy` removed everything again. On 2026-12-23 the two services ran again, without the load balancer, and wrote to BigQuery. Preview mode is not tested. |
| OpenTofu | It validates the same code and makes a plan without credentials. It has not deployed anything. |
| gcloud | It ran on Cloud Run with a real container. Both services passed the health check, and preview mode worked on the `run.app` URL. `destroy.sh` removed everything again. On 2026-12-23 it ran with a real domain over HTTPS, wrote to BigQuery, and preview mode worked on that domain. |
| examples/newsletter | The offline test passes. On 2026-12-23 the site code, templates and SQL ran with a local test page, two test containers, Cloud Run and BigQuery. An event sent through the server showed up in GA4 Realtime. Advertising was a stand-in tag. Meta is not tested. |
| check-image-update | It ran against Google's registry. |
| gtm-export | It exported a small real server container and a small real web container, logged in as a service account. The server container had one item of each type. The web container had a tag, a trigger and two templates. |

These are the versions:

| What | Version |
|---|---|
| sGTM image | 4.10.0 |
| Docker Compose | 5.8.1 |
| Caddy | 2.11.9 |
| Terraform | 1.17.3 |
| OpenTofu | 1.13.12 |
| Google provider for Terraform | 8.12.0 |
| gcloud CLI | 596.0.1 |
| Python | 3.12 |
| Go | 1.27 |

[CI](.github/workflows/ci.yml) runs on every pull request. It checks formatting, syntax and tests.
It never deploys anything.

## Blog series

Link to follow.

## License

[BSD 3-Clause](LICENSE).
