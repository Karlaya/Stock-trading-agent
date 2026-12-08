# Log-based metric tracking guardrail blocks & intent/outcome mismatches in Cloud Logging
resource "google_logging_metric" "guardrail_blocks" {
  project     = var.project_id
  name        = "${replace(var.service_name, "-", "_")}_guardrail_blocks_${var.environment}"
  description = "Counts security/compliance guardrail interceptions emitted by the ADK plugin."
  filter      = "jsonPayload.event=\"guardrail_input_blocked\" OR jsonPayload.event=\"guardrail_trade_notional_blocked\""

  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_logging_metric" "tool_intent_outcome_failures" {
  project     = var.project_id
  name        = "${replace(var.service_name, "-", "_")}_tool_outcome_mismatches_${var.environment}"
  description = "Counts tool executions whose outcome did not fulfill recorded agent intent."
  filter      = "jsonPayload.event_type=\"agent_tool_outcome\" AND jsonPayload.intent_matched_outcome=false"

  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_monitoring_alert_policy" "guardrail_spike_alert" {
  project      = var.project_id
  display_name = "Geo-Equity Advisor Guardrail Spike (${var.environment})"
  combiner     = "OR"

  conditions {
    display_name = "Elevated security guardrail blocks (>5 in 5m)"
    condition_threshold {
      filter          = "metric.type=\"logging.googleapis.com/user/${google_logging_metric.guardrail_blocks.name}\" AND resource.type=\"cloud_run_revision\""
      duration        = "300s"
      comparison      = "COMPARISON_GT"
      threshold_value = 5
      aggregations {
        alignment_period   = "300s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }

  depends_on = [google_logging_metric.guardrail_blocks]
}
