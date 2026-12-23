# Spec

Every deployment in this repository must do what this page says.
The examples differ in how they do it. The service they run is the same.

Each requirement links to the doc it comes from.
Last checked on 2026-12-19, with image version 4.10.0.

## 1. Image

- Run Google's image, unmodified: `gcr.io/cloud-tagging-10302018/gtm-cloud-image`.
- Pin an explicit version, such as `4.10.0`. Do not use `:stable` or `:latest`.
- Run the same version in the tagging service and the preview service.

Google's guides use `:stable`. That tag moves to a new version without asking you.
Google released six versions between 8 October and 14 December 2026.
With a pinned version, an update is a change you make, review and can undo.

Pinning makes updates your job, and they include security fixes.
Google recommends updating at least for every major version.

Pinning does not remove the need to restart.
Google asks you to restart the servers from time to time, so they load the latest server-side tagging code.

The image is built for `linux/amd64` only.

The tagging server sends aggregate usage data to Google about once a minute. You can see it in the log.
Image 4.10.0 has no setting to turn this off.
Google's [terms of service](https://www.google.com/analytics/terms/tag-manager/) say what Google may use the data for.

Sources:
[update the tagging server version](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#update_the_tagging_server_version),
[best practices for the tagging cluster](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#best_practices_2),
[release notes](https://developers.google.com/tag-platform/tag-manager/server-side/release-notes).

## 2. Two services

Both services run the same image. Environment variables decide the role.

| | Tagging service | Preview service |
|---|---|---|
| Job | Receives live traffic. Sends preview requests on to the preview service. | Shows requests in preview mode. |
| Instances | 1 or more. Google recommends at least 2. | Never more than 1. |
| `CONTAINER_CONFIG` | Required | Required, same value |
| `PREVIEW_SERVER_URL` | Required | Do not set |
| `RUN_AS_PREVIEW_SERVER` | Do not set | `true` |
| `GOOGLE_CLOUD_PROJECT` | Your project ID, on Google Cloud | Do not set |

Preview mode breaks if the preview service runs more than one instance.

Sources:
[preview server](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#manually_provision_a_preview_server),
[tagging cluster](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#manually_provision_a_server-side_tagging_cluster),
[number of instances](https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-setup-guide?provisioning=manual#cloud_run_cost).

## 3. Settings

### `CONTAINER_CONFIG`

The config string of your server container.
To find it, open the server container in Tag Manager and click the container ID.
Then click "Manually provision tagging server".

It includes an auth token for your container. Treat it as a secret and never commit it.

The tagging service downloads the container when it starts. With a wrong value, it exits.

#### Where the examples keep it

With Docker Compose, it stays in `.env` on your server.

The two Cloud Run examples set it as a plain environment variable on both services.
Anyone who can read the service configuration can read it.
The Terraform example also keeps it in its state file.

For sensitive values, Google recommends a secret in Secret Manager.
Cloud Run reads the secret when an instance starts and exposes it as the same environment variable.
The examples do not do this yet. This is how it works, untested here:

- Create a secret with the config string and pin a version. Google advises against `latest` for environment variables.
- Give the service account of each service the role `roles/secretmanager.secretAccessor` on that secret.
- With gcloud, replace `CONTAINER_CONFIG=...` in `--update-env-vars` with `--update-secrets=CONTAINER_CONFIG=SECRET_NAME:VERSION`. Also add `--remove-env-vars=CONTAINER_CONFIG`. Without it, gcloud stops with an error if the service already has the plain variable.
- With Terraform, give the `env` block a `value_source { secret_key_ref { secret = ..., version = ... } }` instead of `value`.

Source:
[use secrets on Cloud Run](https://docs.cloud.google.com/run/docs/configuring/services/secrets).

### `PREVIEW_SERVER_URL`

The HTTPS URL of the preview service. The tagging service must be able to reach it.
Image 4.10.0 does not start with an `http://` URL.

Give the preview service its own host name.
Do not put it on a path of the tagging host.
Google warns that with path routing on a load balancer, events do not reach the preview service.

### `RUN_AS_PREVIEW_SERVER`

Set it to `true` on the preview service only.

### `GOOGLE_CLOUD_PROJECT`

The ID of the project that holds your BigQuery or Firestore data.
Templates that do not name a project use this one.

Cloud Run does not set it, so the two Cloud Run examples do.
In a test on 2026-12-23 without it, a template with `BigQuery.insert` wrote no rows.
The server still answered 200, and the template's failure message never showed up in the log.

The service account of the tagging service also needs write access to the tables.

Docker Compose does not set it. Outside Google Cloud the server also needs Google credentials, which the example does not cover.

### Other settings

The examples use only these four. To list all settings, run:

```sh
docker run --rm gcr.io/cloud-tagging-10302018/gtm-cloud-image:4.10.0 server_bin.js --help
```

Sources:
[all settings](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#view_all_available_settings_for_the_docker_image),
[host routing for the preview server](https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-preview-tagging-servers#step_3_add_a_new_rule_and_update_the_ingress_control).

## 4. Port

Both services listen on port `8080`. This is the default of the image.

Source:
[all settings](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#view_all_available_settings_for_the_docker_image).

## 5. Health check

- `GET /healthy` returns status 200 and the text `ok`.
- The platform calls this path on a schedule.
- A server that fails the check should be restarted.

Cloud Run restarts a server that fails its liveness check.
Docker Compose does not. It marks the container as unhealthy and leaves it running.
With Compose, you have to watch for that state yourself.

Sources:
[best practices for the tagging cluster](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#best_practices_2),
[Cloud Run liveness checks](https://docs.cloud.google.com/run/docs/configuring/healthchecks#liveness-probes),
[Docker restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/).

## 6. TLS on a custom domain

- The tagging service answers over HTTPS on your own domain.
- The preview service answers over HTTPS too. It can use any host name.

On the default domain of a cloud provider, the tagging server runs in a third-party context.
There it has no access to server-set cookies.

The examples use a subdomain, such as `sgtm.example.com`.
Google calls the same origin, such as `www.example.com/metrics`, the best practice.
That needs a CDN or load balancer in front of your website, so the examples leave it out.

`sgtm.` is only a placeholder. Pick another name for your subdomain:
the filter list [EasyPrivacy](https://github.com/easylist/easylist/blob/master/easyprivacy/easyprivacy_general.txt)
blocks every host name that starts with `sgtm.`, `ssgtm.` or `load.sgtm.`.
Another name is no guarantee. The same list also blocks some request paths and parameters that sGTM uses, on any host name.

Source:
[custom domain configuration](https://developers.google.com/tag-platform/tag-manager/server-side/custom-domain?option=subdomain).

## 7. CPU

Give each instance at most 1 vCPU.
The server does not use more, and more makes autoscaling worse.
To handle more traffic, add instances.

Source:
[best practices for the tagging cluster](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#best_practices_2).

## 8. Timeouts

Every load balancer, CDN or proxy in front of the services must allow more than 20 seconds.
With a shorter timeout, preview mode does not work correctly.

Source:
[best practices for the preview server](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#best_practices).

## Values for Cloud Run

The two Cloud Run examples use the values from Google's Cloud Run guide for sGTM.

| | Tagging service | Preview service |
|---|---|---|
| Minimum instances | 2 | 0 |
| Maximum instances | 10 | 1 |
| CPU | 1 | 1 |
| Memory | 512 MiB | 512 MiB |
| CPU allocation | Always allocated | Always allocated |
| Request timeout | 60 seconds | 60 seconds |
| Ingress | All traffic | All traffic |
| Access | Unauthenticated | Unauthenticated |

Cloud Run now calls "CPU always allocated" instance-based billing.

You must choose the region. There is no default.
Google's advice is to pick the region closest to your customers.

Sources:
[Cloud Run setup guide, manual provisioning](https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-setup-guide?provisioning=manual#user-interface),
[billing settings](https://docs.cloud.google.com/run/docs/configuring/billing-settings).

### Custom domain on Cloud Run

The examples put a global external Application Load Balancer in front of the tagging service.
Google recommends this for sGTM.

Cloud Run domain mapping is simpler, but it is a preview feature.
Google does not recommend it for production, and it works in 10 regions only.

The load balancer meets requirement 8 without any setting.
Its timeout for Cloud Run backends is fixed at 60 minutes.
The request timeout of the services, 60 seconds, is the limit that counts.

The preview service keeps its default `run.app` URL, which has HTTPS.

Sources:
[custom domain configuration](https://developers.google.com/tag-platform/tag-manager/server-side/custom-domain?option=subdomain),
[domain mapping limits](https://docs.cloud.google.com/run/docs/mapping-custom-domains#limitations),
[timeout for serverless backends](https://docs.cloud.google.com/load-balancing/docs/negs/serverless-neg-concepts#backend-service-limitations).

### Where Google's docs disagree

On three points, the general Google Cloud docs recommend something different from the sGTM guide.
The examples follow the sGTM guide and link the other advice in a comment.

| | sGTM guide, used here | General Google Cloud docs |
|---|---|---|
| Ingress | [All traffic](https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-setup-guide?provisioning=manual#user-interface) | [Only internal and load balancer traffic](https://docs.cloud.google.com/load-balancing/docs/https/setup-global-ext-https-serverless#restrict-ingress), when a load balancer is in front |
| Public access | [Allow unauthenticated calls](https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-setup-guide?provisioning=manual#user-interface) | [Turn off the invoker check](https://docs.cloud.google.com/run/docs/authenticating/public#invoker_check). Use this if your organization blocks public access rules. |
| Instance limits | [Set on the revision](https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-setup-guide?provisioning=manual#command-line) | [Set on the service](https://docs.cloud.google.com/run/docs/configuring/min-instances#service-vs-revision-level) |

## How to check a deployment

Both services must return status 200 and `ok`:

```sh
curl -i https://sgtm.example.com/healthy
curl -i "$PREVIEW_SERVER_URL/healthy"
```

Other paths, such as `/`, return an error unless a client in your container answers them. That is normal.

Then test preview mode:

1. In Tag Manager, open Admin, then Container Settings. Set the server container URL to your tagging domain.
2. Click Preview in the workspace.
3. In another tab, open any path on your tagging domain.
4. The request must show up on the preview page.

If the page stays empty, turn off your ad blocker for it and open it again.
The filter list [EasyPrivacy](https://easylist.to/) blocks requests to every host name that starts with `sgtm.`.
The page itself still opens, but no request shows up.

Source:
[validation](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#validation).
