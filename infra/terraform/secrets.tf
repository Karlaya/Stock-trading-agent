# Secret containers provisioned via IaC. Secret *versions* (actual sensitive values)
# are NEVER committed to source control or Terraform state; operators populate them
# out-of-band via `gcloud secrets versions add`.

resource "google_secret_manager_secret" "gemini_api_key" {
  project   = var.project_id
  secret_id = "${var.service_name}-gemini-api-key-${var.environment}"
  labels    = local.common_labels

  replication {
    auto {}
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_secret_manager_secret" "session_db_url" {
  project   = var.project_id
  secret_id = "${var.service_name}-session-db-url-${var.environment}"
  labels    = local.common_labels

  replication {
    auto {}
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_secret_manager_secret_iam_member" "agent_secret_access" {
  for_each = {
    gemini_api_key = google_secret_manager_secret.gemini_api_key.id
    session_db_url = google_secret_manager_secret.session_db_url.id
  }

  secret_id = each.value
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.agent_runtime.email}"
}
