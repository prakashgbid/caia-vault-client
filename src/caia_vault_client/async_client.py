"""Async variant (httpx.AsyncClient)."""
from __future__ import annotations
import os
import time
from typing import Any

import httpx

from .sync_client import VaultError


class AsyncVaultClient:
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

    async def _login(self, client: httpx.AsyncClient) -> str:
        if not self.role_id or not self.secret_id:
            raise VaultError("VAULT_ROLE_ID/VAULT_SECRET_ID not set")
        r = await client.post(
            f"{self.addr}/v1/auth/approle/login",
            json={"role_id": self.role_id, "secret_id": self.secret_id},
            timeout=self.timeout,
        )
        if r.status_code != 200:
            raise VaultError(f"AppRole login failed status={r.status_code}")
        tok = r.json()["auth"]["client_token"]
        self._token = tok
        self._token_ts = time.time()
        return tok

    async def _ensure_token(self, client: httpx.AsyncClient) -> str:
        if self._token and (time.time() - self._token_ts) < self._cache_ttl:
            return self._token
        return await self._login(client)

    async def read_kv2(self, path: str, client: httpx.AsyncClient | None = None) -> dict[str, Any]:
        owns = client is None
        c = client or httpx.AsyncClient(timeout=self.timeout)
        try:
            token = await self._ensure_token(c)
            p = path.lstrip("/")
            if "/data/" not in p:
                mount, _, rest = p.partition("/")
                p = f"{mount}/data/{rest}"
            r = await c.get(f"{self.addr}/v1/{p}", headers={"X-Vault-Token": token}, timeout=self.timeout)
            if r.status_code != 200:
                raise VaultError(f"KV read {p} status={r.status_code}")
            return r.json()["data"]["data"]
        finally:
            if owns:
                await c.aclose()
