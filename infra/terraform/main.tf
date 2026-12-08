locals {
  required_apis = toset([
    "aiplatform.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudtrace.googleapis.com",
    "dlp.googleapis.com",
    "iam.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "sqladmin.googleapis.com",
  ])
  common_labels = {
    app         = var.service_name
    environment = var.environment
    managed_by  = "terraform"
  }
}

resource "google_project_service" "enabled_apis" {
  for_each           = local.required_apis
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "agent_repo" {
  project       = var.project_id
  location      = var.region
  repository_id = "${var.service_name}-${var.environment}"
  description   = "Docker images for the Geo-Equity Timing Advisor ADK service."
  format        = "DOCKER"
  labels        = local.common_labels

  depends_on = [google_project_service.enabled_apis]
}

resource "google_cloud_run_v2_service" "agent_service" {
  name     = "${var.service_name}-${var.environment}"
  location = var.region
  project  = var.project_id
  ingress  = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
  labels   = local.common_labels

  template {
    service_account = google_service_account.agent_runtime.email
    scaling {
      min_instance_count = 0
      max_instance_count = 5
    }

    volumes {
      name = "cloudsql"
      cloud_sql_instance {
        instances = [google_sql_database_instance.session_store.connection_name]
      }
    }

    containers {
      image = var.container_image

      ports {
        container_port = 8080
      }

      volume_mounts {
        name       = "cloudsql"
        mount_path = "/cloudsql"
      }

      env {
        name  = "ENVIRONMENT"
        value = var.environment
      }
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
      env {
        name  = "GOOGLE_CLOUD_LOCATION"
        value = var.region
      }
      env {
        name  = "GOOGLE_GENAI_USE_VERTEXAI"
        value = "true"
      }
      env {
        name  = "USE_SECRET_MANAGER"
        value = "true"
      }
      env {
        name  = "ENABLE_CLOUD_DLP"
        value = "true"
      }
      env {
        name  = "OTEL_EXPORTER"
        value = "cloud_trace"
      }
      env {
        name  = "OTEL_SERVICE_NAME"
        value = "${var.service_name}-${var.environment}"
      }
      env {
        name  = "FAST_MODEL_NAME"
        value = var.fast_model_name
      }
      env {
        name  = "REASONING_MODEL_NAME"
        value = var.reasoning_model_name
      }
      env {
        name  = "MAX_SINGLE_ORDER_NOTIONAL_USD"
        value = tostring(var.max_single_order_notional_usd)
      }
      env {
        name = "SESSION_DB_URL"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.session_db_url.secret_id
            version = "latest"
          }
        }
      }

      resources {
        limits = {
          cpu    = "2"
          memory = "2Gi"
        }
      }
    }
  }

  depends_on = [
    google_project_service.enabled_apis,
    google_secret_manager_secret_iam_member.agent_secret_access,
  ]
}
