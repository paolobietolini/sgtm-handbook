# Terraform on Cloud Run

Runs sGTM on Google Cloud Run, with a load balancer for TLS on your own domain.
Works with Terraform and with OpenTofu.

> **Starting point, not actively maintained.**
> Last checked on 2026-12-19 with sGTM image 4.10.0, Google provider 8.12.0, Terraform 1.17.3 and OpenTofu 1.13.12.

[SPEC.md](../../SPEC.md) explains every setting. This example does the same as the others in `deploy/`.

## What it creates

- Two Cloud Run services, `server-side-tagging` and `server-side-tagging-preview`.
- Two access rules that make the services public.
- Seven parts of a load balancer, with a fixed IP address and a certificate.

This costs money from the first day. The main README says [what to expect](../../README.md#how-to-choose).

## What you need

- Terraform or OpenTofu, version 1.13 or later.
- The [gcloud CLI](https://docs.cloud.google.com/sdk/docs/install), to log in.
- A Google Cloud project with billing turned on.
- An account that may manage Cloud Run, its access rules and load balancers. The Owner role covers all three.
- A host name, such as `sgtm.example.com`, and access to its DNS records.
- The [config string](../../SPEC.md#container_config) of your server container.

## Deploy

Log in and turn on two APIs. You do this once per project.

```sh
gcloud auth application-default login
gcloud services enable run.googleapis.com compute.googleapis.com --project your-project-id
```

Then deploy:

```sh
cp terraform.tfvars.example terraform.tfvars
# Fill in terraform.tfvars, then:
terraform init
terraform apply
```

## Set the DNS record

At the end, `terraform apply` prints the address of the load balancer:

```
load_balancer_ip = "203.0.113.10"
```

Create a DNS record for your host name with this address:

| Type | Name | Value |
|---|---|---|
| A | `sgtm.example.com` | Your `load_balancer_ip` |

- The name must point to this address only. Remove other A and AAAA records for it.
- If your DNS provider is also a CDN, such as Cloudflare, turn the proxy off for this record. A CDN in between can [stop Google from issuing the certificate](https://docs.cloud.google.com/load-balancing/docs/ssl-certificates/google-managed-certs#multi-perspective-domain-validation).

Google issues the certificate only after that, and it [can take up to 60 minutes](https://docs.cloud.google.com/load-balancing/docs/ssl-certificates/google-managed-certs#certificate-resource-status).
Until then, HTTPS calls to your host name fail.

## Check

```sh
curl -i https://sgtm.example.com/healthy
curl -i "$(terraform output -raw preview_url)/healthy"
```

Both calls must return status 200 and `ok`.
Then [test preview mode](../../SPEC.md#how-to-check-a-deployment).

If a service does not start, read its log. The usual cause is a wrong config string.

```sh
gcloud run services logs read server-side-tagging --region your-region --project your-project-id
```

## Update the image

1. Change the default of `image_version` in `variables.tf`. It covers both services.
2. Commit the change.
3. Run `terraform apply`.

Cloud Run moves traffic to the new version [once it is healthy](https://docs.cloud.google.com/run/docs/resource-model#revisions).

## Good to know

- **State.** Terraform stores the config string in its state file, in plain text. Keep that file private. A team should use a [remote backend](https://developer.hashicorp.com/terraform/language/backend) with access control.
- **OpenTofu.** Type `tofu` instead of `terraform`. The lock file here comes from Terraform. The first `tofu init` rewrites it for OpenTofu's own registry and keeps the same provider version. If you only use OpenTofu, commit the rewritten file in your copy.
- **New region.** Run `terraform destroy` first, then change `region` and apply again. Otherwise the change fails halfway, because [the load balancer still uses the old region](https://registry.terraform.io/providers/hashicorp/google/8.12.0/docs/resources/compute_region_network_endpoint_group).
- **New domain.** If you change `tagging_domain`, the old host name stops working right away. The new one works when its certificate is ready.

## Remove

```sh
terraform destroy
```

Then delete the DNS record, or point it somewhere else. Google [can give the address to another customer](https://docs.cloud.google.com/vpc/docs/reserve-static-external-ip-address#release_ip), who could then run a site under your host name.
