# SPEC 6: TLS on your own domain, with a global external Application Load Balancer.
# Google recommends it for sGTM on Cloud Run:
# https://developers.google.com/tag-platform/tag-manager/server-side/custom-domain?option=subdomain
#
# The steps follow Google's load balancer guide:
# https://docs.cloud.google.com/load-balancing/docs/https/setup-global-ext-https-serverless#creating_the_load_balancer

resource "google_compute_global_address" "tagging" {
  name = "server-side-tagging-ip"
}

resource "google_compute_region_network_endpoint_group" "tagging" {
  name                  = "server-side-tagging-neg"
  region                = var.region
  network_endpoint_type = "SERVERLESS"

  cloud_run {
    service = google_cloud_run_v2_service.tagging.name
  }
}

# SPEC 8: do not set "timeout_sec" here. It is fixed at 60 minutes for Cloud Run, and setting it is an error.
# https://docs.cloud.google.com/load-balancing/docs/negs/serverless-neg-concepts#backend-service-limitations
resource "google_compute_backend_service" "tagging" {
  name                  = "server-side-tagging-backend"
  load_balancing_scheme = "EXTERNAL_MANAGED"

  backend {
    group = google_compute_region_network_endpoint_group.tagging.id
  }
}

resource "google_compute_url_map" "tagging" {
  name            = "server-side-tagging-url-map"
  default_service = google_compute_backend_service.tagging.id
}

# Google creates and renews this certificate.
# It only becomes active after the DNS record of the domain points to the load balancer.
# The domain is part of the name, so that a new domain gets a new certificate before the old one is deleted.
resource "google_compute_managed_ssl_certificate" "tagging" {
  name = "sgtm-${replace(var.tagging_domain, ".", "-")}"

  managed {
    domains = [var.tagging_domain]
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "google_compute_target_https_proxy" "tagging" {
  name             = "server-side-tagging-https-proxy"
  url_map          = google_compute_url_map.tagging.id
  ssl_certificates = [google_compute_managed_ssl_certificate.tagging.id]
}

resource "google_compute_global_forwarding_rule" "tagging" {
  name                  = "server-side-tagging-https"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.tagging.id
  port_range            = "443"
  target                = google_compute_target_https_proxy.tagging.id
}
