"""Secure secret retrieval backed by Google Cloud Secret Manager.

Enforces zero hardcoded credentials across the entire codebase:
1. In Google Cloud environments (`USE_SECRET_MANAGER=true` + `GOOGLE_CLOUD_PROJECT`),
   fetches the latest secret version via `google.cloud.secretmanager`.
2. In local development/CI, reads strictly from injected environment variables
   (never from committed files or string literals).
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any


class SecretRetrievalError(RuntimeError):
    """Raised when a required secret cannot be resolved securely."""


class SecretManagerClient:
    """Thin, testable wrapper over Google Cloud Secret Manager with safe env fallback."""

    def __init__(
        self,
        project_id: str | None = None,
        use_secret_manager: bool | None = None,
        gcp_client: Any | None = None,
    ) -> None:
        self.project_id = project_id or os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
        if use_secret_manager is None:
            self.use_secret_manager = (
                os.getenv("USE_SECRET_MANAGER", "false").lower() == "true"
            )
        else:
            self.use_secret_manager = use_secret_manager
        self._gcp_client = gcp_client

    def _get_gcp_client(self) -> Any:
        if self._gcp_client is not None:
            return self._gcp_client
        try:
            from google.cloud import secretmanager  # type: ignore[import-untyped]
        except ImportError as exc:
            raise SecretRetrievalError(
                "google-cloud-secret-manager is required when USE_SECRET_MANAGER=true."
            ) from exc
        self._gcp_client = secretmanager.SecretManagerServiceClient()
        return self._gcp_client

    def get_secret(
        self,
        secret_name: str,
        *,
        env_var: str | None = None,
        version: str = "latest",
        required: bool = False,
        default: str | None = None,
    ) -> str | None:
        """Resolve a secret from Google Cloud Secret Manager or environment variables.

        Args:
            secret_name: Secret ID in Google Cloud Secret Manager.
            env_var: Local environment variable name used when Secret Manager is disabled.
            version: Secret version to access (default: "latest").
            required: If True, raises `SecretRetrievalError` when no value is found.
            default: Non-sensitive fallback value when `required=False`.
        """
        if self.use_secret_manager:
            if not self.project_id:
                raise SecretRetrievalError(
                    "GOOGLE_CLOUD_PROJECT must be configured when USE_SECRET_MANAGER=true."
                )
            resource_name = (
                f"projects/{self.project_id}/secrets/{secret_name}/versions/{version}"
            )
            try:
                client = self._get_gcp_client()
                response = client.access_secret_version(request={"name": resource_name})
                payload = response.payload.data.decode("utf-8").strip()
                if payload:
                    return payload
            except Exception as exc:  # noqa: BLE001
                if required:
                    raise SecretRetrievalError(
                        f"Failed to access secret '{secret_name}' from Secret Manager."
                    ) from exc

        lookup_env = env_var or secret_name.upper().replace("-", "_")
        env_value = os.getenv(lookup_env, "").strip()
        if env_value:
            return env_value

        if required:
            raise SecretRetrievalError(
                f"Required secret '{secret_name}' (env '{lookup_env}') is not set. "
                "Inject via Google Cloud Secret Manager or runtime environment."
            )
        return default


@lru_cache(maxsize=1)
def get_default_secret_client() -> SecretManagerClient:
    """Return a cached SecretManagerClient configured from runtime environment."""
    return SecretManagerClient()
