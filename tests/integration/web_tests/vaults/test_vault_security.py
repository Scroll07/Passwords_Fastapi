from httpx import AsyncClient
import pytest

from backend.core.settings import get_test_variables
from backend.schemas.vaults import VaultData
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


VAULT_ACTION_ENPOINTS = [
    ["/web/vaults/{vault_id}/delete", {}],
    ["/web/vaults/{vault_id}/rename", "New name"],
    ["/web/vaults/{vault_id}/change-pin", {}],
    ["/web/vaults/{vault_id}/download", {}],
    ["/web/vaults/{vault_id}/status", {}],
]


async def test__get_non_existing_vault__404(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
):
    username = T.TEST_USERNAME
    await user_factory(username=username)
    client = await set_bearer_cookie(u_client=client, username=username)
    response = await client.get(
        url="/web/vaults/404",
    )

    assert response.status_code == 404


async def test__get_vaults__200(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
):
    username = T.TEST_USERNAME
    await user_factory(username=username)
    vault_1 = await vault_factory(vault_name="Test1 vault", username=username)
    vault_2 = await vault_factory(vault_name="Test2 vault", username=username)
    client = await set_bearer_cookie(u_client=client, username=username)
    response = await client.get(
        url="/web/vaults",
    )
    assert response.status_code == 200
    vaults = response.json().get("data")
    assert len(vaults) == 2
    for vault in vaults:
        VaultData.model_validate(vault)  # Checking validation


async def test__get_vaults__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
):
    username = T.TEST_USERNAME
    await user_factory(username=username)

    response = await client.get(  # WITHOUT BEARER COOKIE FOR SPECIAL
        url="/web/vaults",
    )
    assert response.status_code == 401  # ensure no access without bearer cookie


async def test__delete_vault_without_vault_token__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
):
    username = T.TEST_USERNAME
    await user_factory(username=username)
    vault = await vault_factory(vault_name="Test vault", username=username)
    client = await set_bearer_cookie(u_client=client, username=username)
    response = await client.post(
        url=f"/web/vaults/{vault.id}/delete",
    )
    assert response.status_code == 401


async def test__get_another_users_vault__404(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
):
    # Creating users
    user_1 = T.TEST_USERNAME + "_1"
    user_2 = T.TEST_USERNAME + "_2"
    await user_factory(username=user_1)
    await user_factory(username=user_2)

    # Create vault for first user
    vault = await vault_factory(vault_name="Vault", username=user_1)

    # Second user tries to get vault_data using user_1's vault.id
    client = await set_bearer_cookie(u_client=client, username=user_2)
    response = await client.get(
        url=f"/web/vaults/{vault.id}",
    )
    assert response.status_code == 404

async def test__get_another_users_vault_info__404(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
):
    # Creating users
    user_1 = T.TEST_USERNAME + "_1"
    user_2 = T.TEST_USERNAME + "_2"
    await user_factory(username=user_1)
    await user_factory(username=user_2)

    # Create vault for first user
    vault = await vault_factory(vault_name="Vault", username=user_1)

    # Second user tries to get vault_data using user_1's vault.id
    client = await set_bearer_cookie(u_client=client, username=user_2)
    response = await client.get(
        url=f"/web/vaults/{vault.id}/info",
    )
    assert response.status_code == 404


@pytest.mark.parametrize("url, payload", VAULT_ACTION_ENPOINTS)
async def test__vault_action_without_vault_token__401(
    url: str,
    payload: str | dict,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
):
    username = T.TEST_USERNAME
    await user_factory(username=username)
    vault = await vault_factory(vault_name="Test vault", username=username)

    # Request
    url = url.format(vault_id=vault.id)
    client = await set_bearer_cookie(u_client=client, username=username)
    response = await client.post(
        url=url,
        json=payload,
    )
    assert response.status_code == 401
@pytest.mark.parametrize("url, payload", VAULT_ACTION_ENPOINTS)
async def test__vault_action_with_mismatched_vault_token__404(
    url: str,
    payload: str | dict,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
):
    # Create a user
    username = T.TEST_USERNAME
    await user_factory(username=username)

    # Create 2 vaults
    vault_1 = await vault_factory(vault_name="Vault 1", username=username)
    vault_2 = await vault_factory(vault_name="Vault 2", username=username)

    # Vault action request to "Vault 1" using vault token of "Vault 2"
    client = await set_bearer_cookie(u_client=client, username=username)
    client = await set_vault_cookie(u_client=client, vault_id=vault_2.id, username=username)
    url = url.format(vault_id=vault_1.id)
    response = await client.post(
        url=url,
        json=payload,
    )

    assert response.status_code == 404


@pytest.mark.parametrize("url, payload", VAULT_ACTION_ENPOINTS)
async def test__vault_actions_with_stolen_vault_token__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
):
    # Creating users
    user_1 = T.TEST_USERNAME + "_1"
    user_2 = T.TEST_USERNAME + "_2"
    await user_factory(username=user_1)
    await user_factory(username=user_2)

    # Create vault for first user
    vault = await vault_factory(vault_name="Vault", username=user_1)

    # Request with stolen vault_token
    url = url.format(vault_id=vault.id)
    client = await set_bearer_cookie(u_client=client, username=user_2)
    client = await set_vault_cookie(u_client=client, username=user_1, vault_id=vault.id)
    response = await client.post(
        url=url,
        json=payload,
    )

    assert response.status_code == 404


@pytest.mark.parametrize("url, payload", VAULT_ACTION_ENPOINTS)
async def test__vault_actions_ok__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
):
    # Creating user
    username = T.TEST_USERNAME
    await user_factory(username=username)

    # Create vault for user
    vault = await vault_factory(vault_name="Vault", username=username)

    # Request
    url = url.format(vault_id=vault.id)
    client = await set_bearer_cookie(u_client=client, username=username)
    client = await set_vault_cookie(u_client=client, username=username, vault_id=vault.id)
    response = await client.post(
        url=url,
        json=payload,
    )

    assert response.status_code == 200


@pytest.mark.parametrize("url, payload", VAULT_ACTION_ENPOINTS)
async def test__vault_actions_missing_bearer_token__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
):
    # Creating user
    username = T.TEST_USERNAME
    await user_factory(username=username)

    # Create vault for user
    vault = await vault_factory(vault_name="Vault", username=username)

    # Request without bearer token
    url = url.format(vault_id=vault.id)
    client = await set_vault_cookie(u_client=client, username=username, vault_id=vault.id)
    response = await client.post(
        url=url,
        json=payload,
    )

    assert response.status_code == 401


@pytest.mark.parametrize("url, payload", VAULT_ACTION_ENPOINTS)
async def test__vault_actions_bearer_session_is_not_active__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
):
    # Creating user
    username = T.TEST_USERNAME
    await user_factory(username=username)

    # Create vault for user
    vault = await vault_factory(vault_name="Vault", username=username)

    # Logout request (deactivating bearer session)
    client = await set_bearer_cookie(u_client=client, username=username)
    client = await set_vault_cookie(u_client=client, username=username, vault_id=vault.id)
    response = await client.post(
        url="/web/logout",
    )

    url = url.format(vault_id=vault.id)
    response = await client.post(
        url=url,
        json=payload,
    )

    assert response.status_code == 401


@pytest.mark.parametrize("url, payload", VAULT_ACTION_ENPOINTS)
async def test__vault_actions_with_expired_vault_token__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    expired_vault_token_fabric: ExpiredVaultTokenFabricProtocol,
):
    # Creating user
    username = T.TEST_USERNAME
    await user_factory(username=username)

    # Create vault for user
    vault = await vault_factory(vault_name="Vault", username=username)

    # Vault action request
    client = await set_bearer_cookie(u_client=client, username=username)
    v_token = await expired_vault_token_fabric(username=username, vault_id=vault.id)  # expired vault token
    client.cookies.set("vault_token", v_token)
    url = url.format(vault_id=vault.id)
    response = await client.post(
        url=url,
        json=payload,
    )

    assert response.status_code == 401


@pytest.mark.parametrize("url, payload", VAULT_ACTION_ENPOINTS)
async def test__vault_actions_with_swapped_tokens__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_token_fabric: BearerTokenFabricProtocol,
    vault_token_fabric: VaultTokenFabricProtocol,
):
    # Creating user
    username = T.TEST_USERNAME
    await user_factory(username=username)

    # Create vault for user
    vault = await vault_factory(vault_name="Vault", username=username)

    # Vault action request
    url = url.format(vault_id=vault.id)
    bearer_token = await bearer_token_fabric(username=username)
    vault_token = await vault_token_fabric(username=username, vault_id=vault.id)

    client.cookies.set("bearer_token", vault_token)  # SWAPPED TOKENS
    client.cookies.set("vault_token", bearer_token)  # SWAPPED TOKENS
    response = await client.post(
        url=url,
        json=payload,
    )

    assert response.status_code == 401
