#!/usr/bin/env bash
#
# Server-side Google Tag Manager on Cloud Run, with gcloud.
# Starting point, not actively maintained. Last checked on 2026-12-19 with gcloud 596.0.1.
#
# The steps follow two Google guides:
#
# 1. Cloud Run guide for sGTM
#    https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-setup-guide?provisioning=manual#command-line
# 2. Load balancer for Cloud Run
#    https://docs.cloud.google.com/load-balancing/docs/https/setup-global-ext-https-serverless#creating_the_load_balancer
#
# "SPEC 1", "SPEC 2" and so on are sections of SPEC.md in the root of this repository.
#
# You can run this script again to apply changes. It never deletes anything.

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

# Read .env if it exists. Without it, the settings must be environment variables.
if [[ -f .env ]]; then
  set -a
  # shellcheck source=/dev/null
  source .env
  set +a
fi

: "${PROJECT_ID:?Set PROJECT_ID in .env}"
: "${REGION:?Set REGION in .env. There is no default.}"
: "${TAGGING_DOMAIN:?Set TAGGING_DOMAIN in .env}"
: "${CONTAINER_CONFIG:?Set CONTAINER_CONFIG in .env}"

# SPEC 1: one pinned version for both services.
# https://developers.google.com/tag-platform/tag-manager/server-side/release-notes
IMAGE_VERSION="${IMAGE_VERSION:-4.10.0}"
IMAGE="gcr.io/cloud-tagging-10302018/gtm-cloud-image:${IMAGE_VERSION}"

# Use this project in every call, without changing your gcloud configuration.
export CLOUDSDK_CORE_PROJECT="$PROJECT_ID"
export CLOUDSDK_CORE_DISABLE_PROMPTS=1

# gcloud writes its arguments to local log files. Turn that off, because they include CONTAINER_CONFIG.
export CLOUDSDK_CORE_DISABLE_FILE_LOGGING=1

# ---------------------------------------------------------------------------
# The two Cloud Run services
#
# The values come from Google's Cloud Run guide for sGTM:
# https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-setup-guide?provisioning=manual#user-interface
#
# SPEC 2: never more than one preview instance, and at least two tagging instances.
#         Cloud Run's own docs suggest --min and --max, which set the limits on the service.
#         https://docs.cloud.google.com/run/docs/configuring/min-instances#service-vs-revision-level
# SPEC 3: GOOGLE_CLOUD_PROJECT tells templates which project to use for BigQuery and Firestore.
#         Cloud Run does not set it.
# SPEC 4: 8080 is the default port of the image.
#         https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#view_all_available_settings_for_the_docker_image
# SPEC 5: Cloud Run restarts an instance that fails the liveness check. The timing is Cloud Run's default.
#         https://docs.cloud.google.com/run/docs/configuring/healthchecks#liveness-probes
# SPEC 7: at most 1 vCPU. --no-cpu-throttling means that CPU is always allocated.
#         https://docs.cloud.google.com/run/docs/configuring/billing-settings
#
# --ingress all: for the tagging service, Google's load balancer docs suggest
#   internal-and-cloud-load-balancing. Then nobody can go around the load balancer
#   by calling the run.app URL.
#   https://docs.cloud.google.com/load-balancing/docs/https/setup-global-ext-https-serverless#restrict-ingress
#
# --allow-unauthenticated: some organizations block this. In that case, use
#   --no-invoker-iam-check instead.
#   https://docs.cloud.google.com/run/docs/authenticating/public#invoker_check
# ---------------------------------------------------------------------------

echo "Deploying the preview service"
gcloud run deploy server-side-tagging-preview \
  --region "$REGION" \
  --image "$IMAGE" \
  --ingress all \
  --min-instances 0 \
  --max-instances 1 \
  --cpu 1 \
  --memory 512Mi \
  --port 8080 \
  --timeout 60 \
  --liveness-probe httpGet.path=/healthy \
  --allow-unauthenticated \
  --no-cpu-throttling \
  --update-env-vars "RUN_AS_PREVIEW_SERVER=true,CONTAINER_CONFIG=${CONTAINER_CONFIG}"

PREVIEW_SERVER_URL="$(gcloud run services describe server-side-tagging-preview \
  --region "$REGION" --format "value(status.url)")"

echo "Deploying the tagging service"
gcloud run deploy server-side-tagging \
  --region "$REGION" \
  --image "$IMAGE" \
  --ingress all \
  --min-instances 2 \
  --max-instances 10 \
  --cpu 1 \
  --memory 512Mi \
  --port 8080 \
  --timeout 60 \
  --liveness-probe httpGet.path=/healthy \
  --allow-unauthenticated \
  --no-cpu-throttling \
  --update-env-vars "PREVIEW_SERVER_URL=${PREVIEW_SERVER_URL},GOOGLE_CLOUD_PROJECT=${PROJECT_ID},CONTAINER_CONFIG=${CONTAINER_CONFIG}"

# ---------------------------------------------------------------------------
# SPEC 6: TLS on your own domain, with a global external Application Load Balancer
#
# Google recommends it for sGTM on Cloud Run:
# https://developers.google.com/tag-platform/tag-manager/server-side/custom-domain?option=subdomain
# ---------------------------------------------------------------------------

# Creates a part of the load balancer, unless it already exists.
# Usage: create_if_missing <type> <name> <--global or --region=...> [flags for "create"]
create_if_missing() {
  local type="$1" name="$2" scope="$3"
  shift 3
  if gcloud compute "$type" describe "$name" "$scope" >/dev/null 2>&1; then
    echo "Already there: $type $name"
  else
    gcloud compute "$type" create "$name" "$scope" "$@"
  fi
}

echo "Setting up the load balancer"
create_if_missing addresses server-side-tagging-ip --global

create_if_missing network-endpoint-groups server-side-tagging-neg "--region=$REGION" \
  --network-endpoint-type=serverless \
  --cloud-run-service=server-side-tagging

# SPEC 8: do not set a timeout here. It is fixed at 60 minutes for Cloud Run, and setting it is an error.
# https://docs.cloud.google.com/load-balancing/docs/negs/serverless-neg-concepts#backend-service-limitations
create_if_missing backend-services server-side-tagging-backend --global \
  --load-balancing-scheme=EXTERNAL_MANAGED

backends="$(gcloud compute backend-services describe server-side-tagging-backend \
  --global --format "value(backends[].group)")"
if [[ "$backends" != *"/regions/${REGION}/networkEndpointGroups/server-side-tagging-neg"* ]]; then
  gcloud compute backend-services add-backend server-side-tagging-backend --global \
    --network-endpoint-group=server-side-tagging-neg \
    --network-endpoint-group-region="$REGION"
fi

create_if_missing url-maps server-side-tagging-url-map --global \
  --default-service=server-side-tagging-backend

# Google creates and renews this certificate.
# The domain is part of the name, so a new domain gets a new certificate.
CERTIFICATE="sgtm-${TAGGING_DOMAIN//./-}"
create_if_missing ssl-certificates "$CERTIFICATE" --global \
  --domains="$TAGGING_DOMAIN"

create_if_missing target-https-proxies server-side-tagging-https-proxy --global \
  --url-map=server-side-tagging-url-map \
  --ssl-certificates="$CERTIFICATE"

# Switches an existing proxy to the new certificate if TAGGING_DOMAIN has changed.
gcloud compute target-https-proxies update server-side-tagging-https-proxy --global \
  --ssl-certificates="$CERTIFICATE"

create_if_missing forwarding-rules server-side-tagging-https --global \
  --load-balancing-scheme=EXTERNAL_MANAGED \
  --address=server-side-tagging-ip \
  --target-https-proxy=server-side-tagging-https-proxy \
  --ports=443

LOAD_BALANCER_IP="$(gcloud compute addresses describe server-side-tagging-ip \
  --global --format "value(address)")"

cat <<EOT

Done.

Create this DNS record, if you have not done so yet:
  ${TAGGING_DOMAIN}  A  ${LOAD_BALANCER_IP}

Google issues the certificate only after that. It can take up to 60 minutes.

Tagging service: https://${TAGGING_DOMAIN}
Preview service: ${PREVIEW_SERVER_URL}
EOT
