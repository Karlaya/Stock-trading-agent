resource "google_service_account" "agent_runtime" {
  project      = var.project_id
  account_id   = "${var.service_name}-${var.environment}-sa"
  display_name = "Geo-Equity Advisor ADK Runtime Service Account (${var.environment})"
  depends_on   = [google_project_service.enabled_apis]
}

locals {
  runtime_iam_roles = toset([
    "roles/aiplatform.user",         # Gemini / Vertex AI Agent Engine & Memory Bank
    "roles/cloudsql.client",         # Persistent DatabaseSessionService via Cloud SQL
    "roles/cloudtrace.agent",        # OpenTelemetry -> Cloud Trace span export
    "roles/dlp.user",                # Google Cloud Sensitive Data Protection (PII scrubbing)
    "roles/logging.logWriter",       # Structured JSON logs -> Cloud Logging
    "roles/monitoring.metricWriter", # Custom AgentOps metrics
  ])
}

resource "google_project_iam_member" "agent_runtime_roles" {
  for_each = local.runtime_iam_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.agent_runtime.email}"
}
