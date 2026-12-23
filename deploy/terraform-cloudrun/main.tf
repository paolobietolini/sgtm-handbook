# The two Cloud Run services.
#
# "SPEC 1", "SPEC 2" and so on are sections of SPEC.md in the root of this repository.
#
# The values come from Google's Cloud Run guide for sGTM:
# https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-setup-guide?provisioning=manual#user-interface

locals {
  image = "gcr.io/cloud-tagging-10302018/gtm-cloud-image:${var.image_version}"
}

# Shows requests in preview mode.
resource "google_cloud_run_v2_service" "preview" {
  name     = "server-side-tagging-preview"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  # Lets "terraform destroy" remove the service. Set this to true in production.
  deletion_protection = false

  template {
    timeout = "60s"

    # SPEC 2: never more than one preview instance.
    # https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#best_practices
    scaling {
      min_instance_count = 0
      max_instance_count = 1
    }

    containers {
      image = local.image

      # SPEC 4: the default port of the image.
      # https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#view_all_available_settings_for_the_docker_image
      ports {
        container_port = 8080
      }

      # SPEC 7: at most 1 vCPU. "cpu_idle = false" means that CPU is always allocated.
      # https://docs.cloud.google.com/run/docs/configuring/billing-settings
      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        cpu_idle = false
      }

      # SPEC 3
      # https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#required_settings
      env {
        name  = "RUN_AS_PREVIEW_SERVER"
        value = "true"
      }
      env {
        name  = "CONTAINER_CONFIG"
        value = var.container_config
      }

      # SPEC 5: Cloud Run restarts an instance that fails this check. The timing is Cloud Run's default.
      # https://docs.cloud.google.com/run/docs/configuring/healthchecks#liveness-probes
      liveness_probe {
        http_get {
          path = "/healthy"
        }
      }
    }
  }
}

# Receives live traffic.
resource "google_cloud_run_v2_service" "tagging" {
  name     = "server-side-tagging"
  location = var.region

  # Google's load balancer docs suggest INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER here.
  # Then nobody can go around the load balancer by calling the run.app URL.
  # https://docs.cloud.google.com/load-balancing/docs/https/setup-global-ext-https-serverless#restrict-ingress
  ingress = "INGRESS_TRAFFIC_ALL"

  # Lets "terraform destroy" remove the service. Set this to true in production.
  deletion_protection = false

  template {
    timeout = "60s"

    # SPEC 2: Google recommends at least two tagging instances.
    # https://developers.google.com/tag-platform/tag-manager/server-side/cloud-run-setup-guide?provisioning=manual#cloud_run_cost
    #
    # Cloud Run's own docs suggest limits on the service: a "scaling" block outside "template".
    # https://docs.cloud.google.com/run/docs/configuring/min-instances#service-vs-revision-level
    scaling {
      min_instance_count = 2
      max_instance_count = 10
    }

    containers {
      image = local.image

      # SPEC 4: the default port of the image.
      # https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#view_all_available_settings_for_the_docker_image
      ports {
        container_port = 8080
      }

      # SPEC 7: at most 1 vCPU. "cpu_idle = false" means that CPU is always allocated.
      # https://docs.cloud.google.com/run/docs/configuring/billing-settings
      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        cpu_idle = false
      }

      # SPEC 3
      # https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#required_settings_2
      env {
        name  = "PREVIEW_SERVER_URL"
        value = google_cloud_run_v2_service.preview.uri
      }
      # Tells templates which project to use for BigQuery and Firestore. Cloud Run does not set it.
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
      env {
        name  = "CONTAINER_CONFIG"
        value = var.container_config
      }

      # SPEC 5: Cloud Run restarts an instance that fails this check. The timing is Cloud Run's default.
      # https://docs.cloud.google.com/run/docs/configuring/healthchecks#liveness-probes
      liveness_probe {
        http_get {
          path = "/healthy"
        }
      }
    }
  }
}

# Both services accept calls without authentication, as in Google's guide for sGTM.
#
# Some organizations block "allUsers". In that case, remove these two resources
# and set "invoker_iam_disabled = true" on both services.
# https://docs.cloud.google.com/run/docs/authenticating/public#invoker_check
resource "google_cloud_run_v2_service_iam_member" "preview_public" {
  name     = google_cloud_run_v2_service.preview.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_service_iam_member" "tagging_public" {
  name     = google_cloud_run_v2_service.tagging.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}
