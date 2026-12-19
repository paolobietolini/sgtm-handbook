output "load_balancer_ip" {
  description = "Create an A record for tagging_domain with this address."
  value       = google_compute_global_address.tagging.address
}

output "tagging_url" {
  description = "The server container URL to set in Tag Manager."
  value       = "https://${var.tagging_domain}"
}

output "preview_url" {
  description = "URL of the preview service."
  value       = google_cloud_run_v2_service.preview.uri
}
