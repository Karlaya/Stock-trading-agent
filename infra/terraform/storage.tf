resource "random_id" "storage_suffix" {
  byte_length = 4
}

# Persistent PostgreSQL instance backing ADK DatabaseSessionService
resource "google_sql_database_instance" "session_store" {
  project             = var.project_id
  name                = "${var.service_name}-sessions-${var.environment}-${random_id.storage_suffix.hex}"
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = var.environment == "prod"

  settings {
    tier = "db-custom-1-3840"
    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
    }
    ip_configuration {
      ipv4_enabled = false
    }
    user_labels = local.common_labels
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_sql_database" "adk_sessions_db" {
  project  = var.project_id
  name     = "adk_sessions"
  instance = google_sql_database_instance.session_store.name
}

# Durable GCS bucket for golden evaluation datasets and CI regression reports
resource "google_storage_bucket" "eval_artifacts" {
  project                     = var.project_id
  name                        = "${var.project_id}-${var.service_name}-evals-${var.environment}"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels                      = local.common_labels

  versioning {
    enabled = true
  }

  depends_on = [google_project_service.enabled_apis]
}
