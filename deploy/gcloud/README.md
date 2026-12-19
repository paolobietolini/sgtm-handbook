# gcloud on Cloud Run

Runs sGTM on Google Cloud Run, with a load balancer for TLS on your own domain.
One script, `deploy.sh`, follows Google's manual setup guide step by step.

> **Starting point, not actively maintained.**
> Last checked on 2026-12-19 with sGTM image 4.10.0 and gcloud 596.0.1.

[SPEC.md](../../SPEC.md) explains every setting. This example does the same as the others in `deploy/`.

## What it creates

- Two Cloud Run services, `server-side-tagging` and `server-side-tagging-preview`. Both are public.
- Seven parts of a load balancer, with a fixed IP address and a certificate.

This costs money from the first day. The main README says [what to expect](../../README.md#how-to-choose).

## What you need

- The [gcloud CLI](https://docs.cloud.google.com/sdk/docs/install) and Bash.
- A Google Cloud project with billing turned on.
- An account that may manage Cloud Run, its access rules and load balancers. The Owner role covers all three.
- A host name, such as `sgtm.example.com`, and access to its DNS records.
- The [config string](../../SPEC.md#container_config) of your server container.

## Deploy

Log in and turn on two APIs. You do this once per project.

```sh
gcloud auth login
gcloud services enable run.googleapis.com compute.googleapis.com --project your-project-id
```

Then deploy:

```sh
cp .env.example .env
# Fill in .env, then:
./deploy.sh
```

## Set the DNS record

At the end, `deploy.sh` prints the DNS record for your host name:

```
sgtm.example.com  A  203.0.113.10
```

Create it at your DNS provider:

| Type | Name | Value |
|---|---|---|
| A | `sgtm.example.com` | The address from the output |

- The name must point to this address only. Remove other A and AAAA records for it.
- If your DNS provider is also a CDN, such as Cloudflare, turn the proxy off for this record. A CDN in between can [stop Google from issuing the certificate](https://docs.cloud.google.com/load-balancing/docs/ssl-certificates/google-managed-certs#multi-perspective-domain-validation).

Google issues the certificate only after that, and it [can take up to 60 minutes](https://docs.cloud.google.com/load-balancing/docs/ssl-certificates/google-managed-certs#certificate-resource-status).
Until then, HTTPS calls to your host name fail.

## Check

The script prints the URL of the preview service. Use it in the second call.

```sh
curl -i https://sgtm.example.com/healthy
curl -i "$PREVIEW_SERVER_URL/healthy"
```

Both calls must return status 200 and `ok`.
Then [test preview mode](../../SPEC.md#how-to-check-a-deployment).

If a service does not start, read its log. The usual cause is a wrong config string.

```sh
gcloud run services logs read server-side-tagging --region your-region --project your-project-id
```

## Update the image

1. Change the default of `IMAGE_VERSION` in `deploy.sh`. It covers both services.
2. Commit the change.
3. Run `./deploy.sh`.

Cloud Run moves traffic to the new version [once it is healthy](https://docs.cloud.google.com/run/docs/resource-model#revisions).

## Good to know

- **Run it again.** The script updates both services and creates the parts of the load balancer that are missing. It never deletes anything.
- **New region.** If you change `REGION`, the old region keeps running, gets traffic and costs money. To move, [remove everything](#remove) first, then deploy again.
- **New domain.** If you change `TAGGING_DOMAIN`, the old host name stops working right away. The new one works when its certificate is ready.

## Remove

Delete everything in this order. Use your own region and the certificate name of your domain.

```sh
export CLOUDSDK_CORE_PROJECT=your-project-id
gcloud compute forwarding-rules delete server-side-tagging-https --global
gcloud compute target-https-proxies delete server-side-tagging-https-proxy --global
gcloud compute ssl-certificates delete sgtm-sgtm-example-com --global
gcloud compute url-maps delete server-side-tagging-url-map --global
gcloud compute backend-services delete server-side-tagging-backend --global
gcloud compute network-endpoint-groups delete server-side-tagging-neg --region your-region
gcloud compute addresses delete server-side-tagging-ip --global
gcloud run services delete server-side-tagging --region your-region
gcloud run services delete server-side-tagging-preview --region your-region
```

Then delete the DNS record, or point it somewhere else. Google [can give the address to another customer](https://docs.cloud.google.com/vpc/docs/reserve-static-external-ip-address#release_ip), who could then run a site under your host name.
