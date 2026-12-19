# Server-side Google Tag Manager on Cloud Run.
# Starting point, not actively maintained. Last checked on 2026-12-19
# with Terraform 1.17.3 and OpenTofu 1.13.12.

terraform {
  required_version = ">= 1.13"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "8.12.0"
    }
  }
}

provider "google" {
  project = var.project_id
}
