# caia-vault-client

> **Alpha — API stability not yet guaranteed.** External contributions welcome after v1.0.0. Until then this repo is developed in the open by the CAIA team only. See [CONTRIBUTING.md](CONTRIBUTING.md).

[![CI](https://github.com/prakashgbid/caia-vault-client/actions/workflows/ci.yml/badge.svg)](https://github.com/prakashgbid/caia-vault-client/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

**Install** (PyPI publish pending; install from tag):

```bash
pip install "caia-vault-client @ git+https://github.com/prakashgbid/caia-vault-client@v0.1.0"
```

Shared synchronous + async HashiCorp Vault client for CAIA services. Zero LLM,
pure HTTP against Vault's AppRole auth and KV-v2 secrets engine. Extracted
from `caia-jira-bridge/app/vault.py`, `caia-orchestrator/app/config.py`, and
`caia-scheduler/handlers/vault_health.py` per `stolution-reuse-doctrine`
(single-source instead of three copy-pasted vault clients).

Enforces `all-credentials-in-vault`: only bootstrap AppRole credentials
(`VAULT_ADDR` + `VAULT_ROLE_ID`/`VAULT_SECRET_ID`) live in process env —
every other secret is fetched from Vault's KV-v2 store at runtime, never
hardcoded.

## Install

Workspace member of the `caia-platform` uv workspace
(`python/caia-vault-client`, picked up automatically by the root
`[tool.uv.workspace] members = ["python/*"]`). From another package in the
monorepo:

```bash
uv add caia-vault-client --editable ../caia-vault-client
```

Or, for services outside the uv workspace (e.g. `apps/` with a plain
`requirements.txt`):

```
caia-vault-client @ git+https://github.com/prakashgbid/caia-vault-client@v0.1.0
```

A prebuilt wheel is also attached to each [GitHub release](https://github.com/prakashgbid/caia-vault-client/releases).

## Usage

### Sync

```python
from caia_vault_client import VaultClient

# Reads VAULT_ADDR / VAULT_ROLE_ID / VAULT_SECRET_ID from env if not passed explicitly.
vault = VaultClient()

secrets = vault.read_kv2("secret/stolution/prod/litellm")
api_key = vault.read_kv2_field("secret/stolution/prod/litellm", "master_key", default=None)
```

### Async

```python
from caia_vault_client import AsyncVaultClient

vault = AsyncVaultClient()
secrets = await vault.read_kv2("secret/stolution/prod/litellm")
```

Both clients:

- Log in via AppRole (`role_id` + `secret_id`) on first use, then cache the
  Vault token in memory for `cache_ttl_seconds` (default 3600s) before
  re-authenticating.
- Accept either a full KV-v2 data path (`secret/data/foo`) or the shorthand
  mount-relative path (`secret/foo`) — the `data/` segment is auto-injected.
- Raise `VaultError` on any AppRole login failure, missing credentials, or
  non-200 response from Vault. Never return partial/fabricated secret data.
- Accept an optional shared `httpx.Client` / `httpx.AsyncClient` for
  connection pooling across multiple calls; owns and closes its own client
  otherwise.

## Configuration (env vars)

| Var | Default | Purpose |
|---|---|---|
| `VAULT_ADDR` | `http://127.0.0.1:8200` | Vault server address |
| `VAULT_ROLE_ID` (or `ROLE_ID`) | *(empty)* | AppRole role_id — bootstrap-only, inject via ESO/secret mount |
| `VAULT_SECRET_ID` (or `SECRET_ID`) | *(empty)* | AppRole secret_id — bootstrap-only, inject via ESO/secret mount |

## Tests

```bash
cd python/caia-vault-client
pip install -e ".[dev]"
pytest -v
```

6 cases (respx-mocked httpx, no live Vault required): successful login +
read, `read_kv2_field` default fallback, missing-credentials error, failed
login error, token caching across repeated reads, and the async client's
happy path.
