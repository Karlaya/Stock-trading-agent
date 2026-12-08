output "cloud_run_service_uri" {
  description = "URL of the deployed Geo-Equity Advisor Cloud Run service."
  value       = google_cloud_run_v2_service.agent_service.uri
}

output "runtime_service_account_email" {
  description = "Least-privilege service account email assigned to the agent runtime."
  value       = google_service_account.agent_runtime.email
}

output "session_sql_connection_name" {
  description = "Cloud SQL PostgreSQL connection name for ADK DatabaseSessionService."
  value       = google_sql_database_instance.session_store.connection_name
}

output "secret_manager_ids" {
  description = "Secret Manager resource IDs (populate versions out-of-band)."
  value = {
    gemini_api_key = google_secret_manager_secret.gemini_api_key.id
    session_db_url = google_secret_manager_secret.session_db_url.id
  }
}

output "eval_artifacts_bucket" {
  description = "GCS bucket storing golden evaluation datasets and CI reports."
  value       = google_storage_bucket.eval_artifacts.name
}
