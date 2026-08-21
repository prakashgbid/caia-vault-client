"""Synchronous Vault AppRole + KV-v2 client (blocking httpx)."""
from __future__ import annotations
import logging
import os
import time
from typing import Any

import httpx

log = logging.getLogger("caia_vault_client")


class VaultError(RuntimeError):
    pass


class VaultClient:
    """Thread-unsafe; construct one per event loop / worker."""

    def __init__(
        self,
        addr: str | None = None,
        role_id: str | None = None,
        secret_id: str | None = None,
        timeout: float = 10.0,
        cache_ttl_seconds: int = 3600,
    ) -> None:
        self.addr = (addr or os.environ.get("VAULT_ADDR", "http://127.0.0.1:8200")).rstrip("/")
        self.role_id = role_id or os.environ.get("VAULT_ROLE_ID") or os.environ.get("ROLE_ID", "")
        self.secret_id = secret_id or os.environ.get("VAULT_SECRET_ID") or os.environ.get("SECRET_ID", "")
        self.timeout = timeout
        self._token: str | None = None
        self._token_ts: float = 0.0
        self._cache_ttl = cache_ttl_seconds

    def _login(self, client: httpx.Client) -> str:
        if not self.role_id or not self.secret_id:
            raise VaultError("VAULT_ROLE_ID/VAULT_SECRET_ID not set")
        r = client.post(
            f"{self.addr}/v1/auth/approle/login",
            json={"role_id": self.role_id, "secret_id": self.secret_id},
            timeout=self.timeout,
        )
        if r.status_code != 200:
            raise VaultError(f"AppRole login failed status={r.status_code} body={r.text[:200]}")
        tok = r.json()["auth"]["client_token"]
        self._token = tok
        self._token_ts = time.time()
        return tok

    def _ensure_token(self, client: httpx.Client) -> str:
        if self._token and (time.time() - self._token_ts) < self._cache_ttl:
            return self._token
        return self._login(client)

    def read_kv2(self, path: str, client: httpx.Client | None = None) -> dict[str, Any]:
        """Read from a KV-v2 mount. `path` may include 'secret/data/...' or just 'secret/foo' (data/ auto-injected)."""
        owns = client is None
        c = client or httpx.Client(timeout=self.timeout)
        try:
            token = self._ensure_token(c)
            p = path.lstrip("/")
            if "/data/" not in p:
                mount, _, rest = p.partition("/")
                p = f"{mount}/data/{rest}"
            r = c.get(f"{self.addr}/v1/{p}", headers={"X-Vault-Token": token}, timeout=self.timeout)
            if r.status_code != 200:
                raise VaultError(f"KV read {p} status={r.status_code}")
            return r.json()["data"]["data"]
        finally:
            if owns:
                c.close()

    def read_kv2_field(self, path: str, field: str, default: Any = None) -> Any:
        return self.read_kv2(path).get(field, default)
