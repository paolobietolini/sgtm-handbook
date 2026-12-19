output "preview_url" {
  description = "URL of the preview service."
  value       = google_cloud_run_v2_service.preview.uri
}
