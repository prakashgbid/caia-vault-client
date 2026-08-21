"""Tests for caia-vault-client. Uses respx to mock httpx."""
import httpx
import pytest
import respx

from caia_vault_client import VaultClient, AsyncVaultClient, VaultError


@respx.mock
def test_login_and_read_success():
    respx.post("http://vault:8200/v1/auth/approle/login").mock(
        return_value=httpx.Response(200, json={"auth": {"client_token": "tok-123"}})
    )
    respx.get("http://vault:8200/v1/secret/data/foo").mock(
        return_value=httpx.Response(200, json={"data": {"data": {"api_key": "sk-xyz"}}})
    )
    v = VaultClient(addr="http://vault:8200", role_id="r", secret_id="s")
    assert v.read_kv2("secret/foo") == {"api_key": "sk-xyz"}


@respx.mock
def test_read_kv2_field_default():
    respx.post("http://vault:8200/v1/auth/approle/login").mock(
        return_value=httpx.Response(200, json={"auth": {"client_token": "t"}})
    )
    respx.get("http://vault:8200/v1/secret/data/foo").mock(
        return_value=httpx.Response(200, json={"data": {"data": {}}})
    )
    v = VaultClient(addr="http://vault:8200", role_id="r", secret_id="s")
    assert v.read_kv2_field("secret/foo", "missing", default="fallback") == "fallback"


@respx.mock
def test_login_missing_creds_raises():
    v = VaultClient(addr="http://vault:8200", role_id="", secret_id="")
    with pytest.raises(VaultError):
        v.read_kv2("secret/foo")


@respx.mock
def test_login_failure_raises():
    respx.post("http://vault:8200/v1/auth/approle/login").mock(
        return_value=httpx.Response(403, text="denied")
    )
    v = VaultClient(addr="http://vault:8200", role_id="r", secret_id="s")
    with pytest.raises(VaultError):
        v.read_kv2("secret/foo")


@respx.mock
def test_token_caching():
    login_route = respx.post("http://vault:8200/v1/auth/approle/login").mock(
        return_value=httpx.Response(200, json={"auth": {"client_token": "t1"}})
    )
    respx.get("http://vault:8200/v1/secret/data/foo").mock(
        return_value=httpx.Response(200, json={"data": {"data": {"v": 1}}})
    )
    v = VaultClient(addr="http://vault:8200", role_id="r", secret_id="s", cache_ttl_seconds=60)
    v.read_kv2("secret/foo")
    v.read_kv2("secret/foo")
    assert login_route.call_count == 1


@pytest.mark.asyncio
@respx.mock
async def test_async_client_success():
    respx.post("http://vault:8200/v1/auth/approle/login").mock(
        return_value=httpx.Response(200, json={"auth": {"client_token": "t"}})
    )
    respx.get("http://vault:8200/v1/secret/data/foo").mock(
        return_value=httpx.Response(200, json={"data": {"data": {"k": "v"}}})
    )
    v = AsyncVaultClient(addr="http://vault:8200", role_id="r", secret_id="s")
    got = await v.read_kv2("secret/foo")
    assert got == {"k": "v"}
