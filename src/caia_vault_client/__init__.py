"""caia-vault-client: sync + async KV-v2 fetch with AppRole login.

Extracted from caia-jira-bridge/app/vault.py, caia-orchestrator/app/config.py,
caia-scheduler/handlers/vault_health.py per stolution-reuse-doctrine.

Zero LLM. Pure HTTP against Vault's KV-v2 API. Bootstrap-only creds
(VAULT_ADDR + VAULT_ROLE_ID/VAULT_SECRET_ID) live in env; all other
secrets are fetched at runtime per all-credentials-in-vault.
"""
from .sync_client import VaultClient, VaultError
from .async_client import AsyncVaultClient

__all__ = ["VaultClient", "AsyncVaultClient", "VaultError"]
__version__ = "0.1.0"
