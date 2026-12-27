import pytest
from httpx import AsyncClient

from backend.core.settings import get_test_variables
from tests.integration.types import (
    ExpiredVaultTokenFabricProtocol,
    SetBearerCookieProtocol,
    SetVaultCookieProtocol,
    UserFabricProtocol,
    VaultFabricProtocol,
    BearerTokenFabricProtocol,
    VaultTokenFabricProtocol,
)


T = get_test_variables()  # Test Variables

PASSWORD_ACTIONS = [
    ("/web/vaults/{vault_id}/passwords/add", {"pas_data": {"service": "s", "username": "u", "password": "p", "note": ""}, "gen": False}),
    ("/web/vaults/{vault_id}/passwords/get", {"get_all": True}),
    ("/web/vaults/{vault_id}/passwords/update", {"service": "s", "username": "u", "password": "p", "note": ""}),
    ("/web/vaults/{vault_id}/passwords/delete", {"service": "s", "delete_all": False}),
]

@pytest.mark.parametrize('url, payload', PASSWORD_ACTIONS)
async def test__missing_bearer_cookie__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
    #===============#
    url: str,
    payload: dict
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=username)
    
    # Request missing bearer cookie
    url = url.format(vault_id=vault.id)
    await set_vault_cookie(u_client=client, vault_id=vault.id)
    response = await client.post(
        url=url,
        json=payload
    )
    assert response.status_code == 401
    
@pytest.mark.parametrize('url, payload', PASSWORD_ACTIONS)
async def test__missing_vault_cookie__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    #===============#
    url: str,
    payload: dict
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=username)
    
    # Request missing vault cookie
    url = url.format(vault_id=vault.id)
    await set_bearer_cookie(u_client=client)
    response = await client.post(
        url=url,
        json=payload
    )
    assert response.status_code == 401
    

@pytest.mark.parametrize('url, payload', PASSWORD_ACTIONS)
async def test__swapped_tokens__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_token_fabric: BearerTokenFabricProtocol,
    vault_token_fabric: VaultTokenFabricProtocol,
    #===============#
    url: str,
    payload: dict
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=username)
    
    # Request with swapped tokens
    url = url.format(vault_id=vault.id)
    bearer_token = await bearer_token_fabric(username=username)
    vault_token = await vault_token_fabric(username=username, vault_id=vault.id)
    client.cookies.set("bearer_token", vault_token)  # SWAPPED TOKENS
    client.cookies.set("vault_token", bearer_token)  # SWAPPED TOKENS
    response = await client.post(
        url=url,
        json=payload
    )
    assert response.status_code == 401
    
@pytest.mark.parametrize('url, payload', PASSWORD_ACTIONS)
async def test__non_exist_vault__404(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    #===============#
    url: str,
    payload: dict
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=username)
    
    # Request to non exists vault
    url = url.format(vault_id=404)
    await set_bearer_cookie(u_client=client)
    await set_vault_cookie(u_client=client, vault_id=vault.id)
    response = await client.post(
        url=url,
        json=payload
    )
    assert response.status_code == 404    

@pytest.mark.parametrize('url, payload', PASSWORD_ACTIONS)
async def test__mismatched_vault_token__404(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    #===============#
    url: str,
    payload: dict
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    
    
    vault_1 = await vault_factory(vault_name=T.TEST_VAULT_NAME+"_1", username=username)
    vault_2 = await vault_factory(vault_name=T.TEST_VAULT_NAME+"_2", username=username)
    
    # Request to "Vault 1" using vault token of "Vault 2"
    url = url.format(vault_id=vault_1.id)
    await set_bearer_cookie(u_client=client)
    await set_vault_cookie(u_client=client, vault_id=vault_2.id)
    response = await client.post(
        url=url,
        json=payload
    )
    assert response.status_code == 404  
    
@pytest.mark.parametrize('url, payload', PASSWORD_ACTIONS)
async def test__another_users_vault__404(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
    #===============#
    url: str,
    payload: dict
):
    victim_username = T.TEST_USERNAME
    attacker_username = T.TEST_USERNAME + "_attacker"

    await user_factory(username=victim_username)
    victim_vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=victim_username)

    await user_factory(username=attacker_username)
    attacker_vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=attacker_username)

    # Attacker uses their own valid cookies to access victim's vault
    await set_bearer_cookie(u_client=client, username=attacker_username)
    await set_vault_cookie(u_client=client, username=attacker_username, vault_id=attacker_vault.id)

    url = url.format(vault_id=victim_vault.id)
    response = await client.post(url=url, json=payload)
    assert response.status_code == 404


@pytest.mark.parametrize('url, payload', PASSWORD_ACTIONS)
async def test__stolen_vault_token__404(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_token_fabric: BearerTokenFabricProtocol,
    vault_token_fabric: VaultTokenFabricProtocol,
    #===============#
    url: str,
    payload: dict
):
    victim_username = T.TEST_USERNAME
    attacker_username = T.TEST_USERNAME + "_attacker"

    await user_factory(username=victim_username)
    victim_vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=victim_username)

    await user_factory(username=attacker_username)

    attacker_bearer_token = await bearer_token_fabric(username=attacker_username)
    stolen_vault_token = await vault_token_fabric(username=victim_username, vault_id=victim_vault.id)

    client.cookies.clear()
    client.cookies.set("bearer_token", attacker_bearer_token)
    client.cookies.set("vault_token", stolen_vault_token)

    url = url.format(vault_id=victim_vault.id)
    response = await client.post(url=url, json=payload)
    assert response.status_code == 404



@pytest.mark.parametrize('url, payload', PASSWORD_ACTIONS)
async def test__bearer_session_is_not_active__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
    #===============#
    url: str,
    payload: dict
):
    username = T.TEST_USERNAME
    await user_factory(username=username)
    vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=username)

    # Logout request (deactivating bearer session)
    client = await set_bearer_cookie(u_client=client, username=username)
    client = await set_vault_cookie(u_client=client, username=username, vault_id=vault.id)
    old_bearer_token = client.cookies.get("bearer_token")

    logout_response = await client.post(url="/web/logout")
    assert logout_response.status_code == 303

    if old_bearer_token:
        client.cookies.set("bearer_token", old_bearer_token)

    url = url.format(vault_id=vault.id)
    response = await client.post(url=url, json=payload)
    assert response.status_code == 401


@pytest.mark.parametrize('url, payload', PASSWORD_ACTIONS)
async def test__expired_vault_token__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    expired_vault_token_fabric: ExpiredVaultTokenFabricProtocol,
    #===============#
    url: str,
    payload: dict
):
    username = T.TEST_USERNAME
    await user_factory(username=username)
    vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=username)

    await set_bearer_cookie(u_client=client, username=username)
    v_token = await expired_vault_token_fabric(username=username, vault_id=vault.id)
    client.cookies.set("vault_token", v_token)

    url = url.format(vault_id=vault.id)
    response = await client.post(url=url, json=payload)
    assert response.status_code == 401


@pytest.mark.parametrize('url, payload', PASSWORD_ACTIONS)
async def test__corrupted_vault_token__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    #===============#
    url: str,
    payload: dict
):
    username = T.TEST_USERNAME
    await user_factory(username=username)
    vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=username)

    await set_bearer_cookie(u_client=client, username=username)
    client.cookies.set("vault_token", "invalid.corrupted.token")

    url = url.format(vault_id=vault.id)
    response = await client.post(url=url, json=payload)
    assert response.status_code == 401

    