variable "project_id" {
  description = "ID of your Google Cloud project."
  type        = string
}

# No default, on purpose. Google's advice is to pick the region closest to your customers.
# https://docs.cloud.google.com/run/docs/locations
variable "region" {
  description = "Cloud Run region."
  type        = string
}

variable "tagging_domain" {
  description = "Host name of the tagging service, such as sgtm.example.com."
  type        = string
}

variable "container_config" {
  description = "Config string of your server container. SPEC.md, section 3, says where to find it."
  type        = string
  sensitive   = true
}

# SPEC 1: one pinned version for both services.
# https://developers.google.com/tag-platform/tag-manager/server-side/release-notes
variable "image_version" {
  description = "Version of the sGTM image. Always an explicit version, never stable or latest."
  type        = string
  default     = "4.10.0"
}
