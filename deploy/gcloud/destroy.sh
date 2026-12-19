#!/usr/bin/env bash
#
# Deletes everything that deploy.sh creates.
# Starting point, not actively maintained. Last checked on 2026-12-19 with gcloud 596.0.1.
#
# It shows what it found and deletes nothing until you answer "yes".
# If it stops with an error, run it again. It continues with what is left.

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

# Read .env if it exists. Without it, the settings must be environment variables.
# They must be the same as for deploy.sh.
if [[ -f .env ]]; then
  set -a
  # shellcheck source=/dev/null
  source .env
  set +a
fi

: "${PROJECT_ID:?Set PROJECT_ID in .env}"
: "${REGION:?Set REGION in .env. There is no default.}"
: "${TAGGING_DOMAIN:?Set TAGGING_DOMAIN in .env}"

# Use this project in every call, without changing your gcloud configuration.
# gcloud does not ask for each thing, because this script asks once for everything.
export CLOUDSDK_CORE_PROJECT="$PROJECT_ID"
export CLOUDSDK_CORE_DISABLE_PROMPTS=1

# Everything that deploy.sh creates. The order matters: Google does not delete a part
# of the load balancer while another part still uses it.
# https://docs.cloud.google.com/load-balancing/docs/https/setup-global-ext-https-serverless#delete-serverless-neg
created=(
  "compute forwarding-rules server-side-tagging-https --global"
  "compute target-https-proxies server-side-tagging-https-proxy --global"
  "compute ssl-certificates sgtm-${TAGGING_DOMAIN//./-} --global"
  "compute url-maps server-side-tagging-url-map --global"
  "compute backend-services server-side-tagging-backend --global"
  "compute network-endpoint-groups server-side-tagging-neg --region=$REGION"
  "compute addresses server-side-tagging-ip --global"
  "run services server-side-tagging --region=$REGION"
  "run services server-side-tagging-preview --region=$REGION"
)

# Find out what exists. "list" fails if gcloud cannot look, for example without a login.
# Then this script stops, instead of telling you that everything is gone.
echo "Looking in project ${PROJECT_ID}"
found=()
for item in "${created[@]}"; do
  read -r group type name scope <<<"$item"
  if [[ "$group" == "run" ]]; then
    match="$(gcloud run services list "$scope" \
      --filter="metadata.name=$name" --format="value(metadata.name)")"
  else
    # Here the flag is called --regions, not --region.
    match="$(gcloud compute "$type" list "${scope/--region=/--regions=}" \
      --filter="name=$name" --format="value(name)")"
  fi
  if [[ -n "$match" ]]; then
    found+=("$item")
  fi
done

if [[ "${#found[@]}" -eq 0 ]]; then
  echo "Nothing left to delete."
  exit 0
fi

echo "This will be deleted:"
printf '  %s\n' "${found[@]}"
read -r -p "Only 'yes' will be accepted: " answer || true
if [[ "$answer" != "yes" ]]; then
  echo "Nothing was deleted."
  exit 1
fi

for item in "${found[@]}"; do
  read -r group type name scope <<<"$item"
  gcloud "$group" "$type" delete "$name" "$scope"
done

cat <<EOT

Done.

Now delete the DNS record of ${TAGGING_DOMAIN}, or point it somewhere else.
Google can give its address to another customer.
EOT
