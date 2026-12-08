variable "project_id" {
  description = "Target Google Cloud project ID for the Geo-Equity Advisor agent."
  type        = string
}

variable "region" {
  description = "Primary Google Cloud region (e.g., us-central1)."
  type        = string
  default     = "us-central1"
}

variable "environment" {
  description = "Deployment environment label (dev, staging, prod)."
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod."
  }
}

variable "service_name" {
  description = "Base name for Cloud Run, Artifact Registry, and IAM resources."
  type        = string
  default     = "geo-equity-advisor"
}

variable "container_image" {
  description = "Container image URI built from the root Dockerfile."
  type        = string
  default     = "us-central1-docker.pkg.dev/YOUR_PROJECT_ID/geo-equity-advisor/agent:latest"
}

variable "fast_model_name" {
  description = "Fast-tier Gemini model used for parallel specialists and self-evaluation."
  type        = string
  default     = "gemini-2.5-flash"
}

variable "reasoning_model_name" {
  description = "Reasoning-tier Gemini model used for Coordinator and Timing Synthesizer."
  type        = string
  default     = "gemini-2.5-pro"
}

variable "max_single_order_notional_usd" {
  description = "Policy guardrail ceiling (USD) for simulated paper-trade staging."
  type        = number
  default     = 25000
}
