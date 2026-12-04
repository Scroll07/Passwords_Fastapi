from httpx import AsyncClient
import pytest

from backend.schemas.vaults import VaultData
from tests.integration.api_tests.types import (
    UserFabricProtocol, 
    VaultFabricProtocol,
    BearerFabricProtocol,
    BearerHeaderFabricProtocol,
    VaultHeaderFabricProtocol,
    VaultBearerHeadersFabricProtocol,
    ExpiredVaultTokenFabricProtocol
)

USERNAME = 'username'
VAULT_ACTION_ENPOINTS = [
        ["/api/vaults/{vault_id}/delete", {}],
        ["/api/vaults/{vault_id}/rename", "New name"],
        ["/api/vaults/{vault_id}/change-pin", {}],
        ["/api/vaults/{vault_id}/download", {}],
        ["/api/vaults/{vault_id}/status", {}]
    ]



async def test__get_non_existing_vault__404(
    client: AsyncClient, 
    user_factory: UserFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol 
    ):
    username = USERNAME
    await user_factory(username=username)
    header = await bearer_header_fabric(username=username)
    
    response = await client.get(
        url='/api/vaults/404',
        headers=header
    )

    assert response.status_code == 404

async def test__get_vault__200(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    ):
    username = USERNAME
    await user_factory(username=username)
    vault_id = await vault_factory(vault_name='Test vault', username=username)
    header = await bearer_header_fabric(username=username)
    
    response = await client.get(
        url=f'/api/vaults/{vault_id}',
        headers=header
    )
    assert response.status_code == 200
    VaultData.model_validate(response.json().get('vault')) # Checking validation

async def test__get_vault__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    ):
    username = USERNAME
    await user_factory(username=username)
    vault_id = await vault_factory(vault_name='Test vault', username=username)
    response = await client.get(
        url=f'/api/vaults/{vault_id}',
        # headers=header WITHOUT BEARER TOKEN FOR SPECIAL
    )
    assert response.status_code == 401 # ensure no access without bearer token

async def test__get_vaults__200(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    ):
    username = USERNAME
    await user_factory(username=username)
    v1_id = await vault_factory(vault_name='Test1 vault', username=username)
    v2_id = await vault_factory(vault_name='Test2 vault', username=username)    
    header = await bearer_header_fabric(username=username)
    
    response = await client.get(
        url='/api/vaults',
        headers=header
    )
    assert response.status_code == 200
    vaults = response.json().get('vaults')
    assert len(vaults) == 2
    for vault in vaults:
        VaultData.model_validate(vault) # Checking validation
 

async def test__get_vaults__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    ):
    username = USERNAME
    await user_factory(username=username)

    response = await client.get(
        url='/api/vaults',
        # headers=header WITHOUT BEARER TOKEN FOR SPECIAL
    )
    assert response.status_code == 401 # ensure no access without bearer token  


async def test__delete_vault_without_vault_token__401(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    ):
    username = USERNAME
    await user_factory(username=username)
    vault_id = await vault_factory(vault_name='Test vault', username=username)
    header = await bearer_header_fabric(username=username)
    
    response = await client.post(
        url=f'/api/vaults/{vault_id}/delete',
        headers=header
    )
    assert response.status_code == 401
    
async def test__get_another_users_vault__404(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
):
    # Creating users
    user_1 = USERNAME + '_1'
    user_2 = USERNAME + '_2'
    await user_factory(username=user_1)
    await user_factory(username=user_2)
    
    # Create vault for first user
    vault_id = await vault_factory(vault_name="Vault", username=user_1)
    
    # Second user tries to get vault_data using user_1's vault_id
    header = await bearer_header_fabric(username=user_2)
    response = await client.get(
        url=f"/api/vaults/{vault_id}",
        headers=header
    )
    assert response.status_code == 404


@pytest.mark.parametrize(
    "url, payload", VAULT_ACTION_ENPOINTS
)
async def test__vault_action_without_vault_token__401(
    url: str,
    payload: str | dict,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    ):
    username = USERNAME
    await user_factory(username=username)
    vault_id = await vault_factory(vault_name='Test vault', username=username)
    
    # Request
    header = await bearer_header_fabric(username=username)
    url = url.format(vault_id=vault_id)
    response = await client.post(
        url=url,
        headers=header,
        json=payload
    )
    assert response.status_code == 401
     

@pytest.mark.parametrize(
    "url, payload", VAULT_ACTION_ENPOINTS
)
async def test__vault_action_with_mismatched_vault_token__404(
    url: str,
    payload: str | dict,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    vault_header_fabric: VaultHeaderFabricProtocol
):
    # Create a user
    username = USERNAME
    await user_factory(username=username)
    
    # Create 2 vaults
    v_1_id = await vault_factory(vault_name="Vault 1", username=username)
    v_2_id = await vault_factory(vault_name="Vault 2", username=username)
    
    # Vault action request to "Vault 1" using vault token of "Vault 2"
    b_header = await bearer_header_fabric(username=username)
    v_header = await vault_header_fabric(username=username, vault_id=v_2_id)
    headers = {
        "Authorization": f'Bearer {b_header['Authorization']}',
        "Vault": v_header['Vault']
    }
    url = url.format(vault_id=v_1_id)
    response = await client.post(
        url=url,
        headers=headers,
        json=payload
    )

    assert response.status_code == 404    
    
    
@pytest.mark.parametrize(
    "url, payload", VAULT_ACTION_ENPOINTS
)
async def test__vault_actions_with_stolen_vault_token__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    vault_header_fabric: VaultHeaderFabricProtocol
):
    # Creating users
    user_1 = USERNAME + '_1'
    user_2 = USERNAME + '_2'
    await user_factory(username=user_1)
    await user_factory(username=user_2)
    
    # Create vault for first user
    vault_id = await vault_factory(vault_name="Vault", username=user_1)
    
    # Request with stolen vault_token
    b_header = await bearer_header_fabric(username=user_2)
    v_header = await vault_header_fabric(username=user_1, vault_id=vault_id)
    headers = {
        "Authorization": f'Bearer {b_header['Authorization']}',
        "Vault": v_header['Vault']
    }
    
    url = url.format(vault_id=vault_id)
    response = await client.post(
        url=url,
        headers=headers,
        json=payload
    )
    
    assert response.status_code == 404
    
@pytest.mark.parametrize(
    "url, payload", VAULT_ACTION_ENPOINTS
)
async def test__vault_actions_ok__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    vault_header_fabric: VaultHeaderFabricProtocol
):
    # Creating user
    user = USERNAME
    await user_factory(username=user)
    
    # Create vault for user
    vault_id = await vault_factory(vault_name="Vault", username=user)
    
    # Request
    b_header = await bearer_header_fabric(username=user)
    v_header = await vault_header_fabric(username=user, vault_id=vault_id)
    headers = {
        "Authorization": f'Bearer {b_header['Authorization']}',
        "Vault": v_header['Vault']
    }
    
    url = url.format(vault_id=vault_id)
    response = await client.post(
        url=url,
        headers=headers,
        json=payload
    )
    
    assert response.status_code == 200
    
@pytest.mark.parametrize(
    "url, payload", VAULT_ACTION_ENPOINTS
)
async def test__vault_actions_missing_bearer_token__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    vault_header_fabric: VaultHeaderFabricProtocol
):
    # Creating user
    user = USERNAME
    await user_factory(username=user)
    
    # Create vault for user
    vault_id = await vault_factory(vault_name="Vault", username=user)
    
    # Request without bearer token
    v_header = await vault_header_fabric(username=user, vault_id=vault_id)
    headers = {
        # "Authorization": f'Bearer {b_header['Authorization']}',
        "Vault": v_header['Vault']
    }
    
    url = url.format(vault_id=vault_id)
    response = await client.post(
        url=url,
        headers=headers,
        json=payload
    )
    
    assert response.status_code == 401
    
    
@pytest.mark.parametrize(
    "url, payload", VAULT_ACTION_ENPOINTS
)
async def test__vault_actions_bearer_session_is_not_active__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    vault_header_fabric: VaultHeaderFabricProtocol
):
    # Creating user
    user = USERNAME
    await user_factory(username=user)
    
    # Create vault for user
    vault_id = await vault_factory(vault_name="Vault", username=user)
    
    # Logout request (deactivating bearer session)
    b_header = await bearer_header_fabric(username=user)
    v_header = await vault_header_fabric(username=user, vault_id=vault_id)
    headers = {
        "Authorization": f'Bearer {b_header['Authorization']}',
        "Vault": v_header['Vault']
    }
    response = await client.post(
        url='/api/logout',
        headers=headers
    )
        
    url = url.format(vault_id=vault_id)
    response = await client.post(
        url=url,
        headers=headers,
        json=payload
    )
    
    assert response.status_code == 401


@pytest.mark.parametrize(
    "url, payload", VAULT_ACTION_ENPOINTS
)
async def test__vault_actions_with_expired_vault_token__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    expired_vault_token_fabric: ExpiredVaultTokenFabricProtocol
):
    # Creating user
    user = USERNAME
    await user_factory(username=user)
    
    # Create vault for user
    vault_id = await vault_factory(vault_name="Vault", username=user)
    
    # Vault action request
    b_header = await bearer_header_fabric(username=user)
    v_token = await expired_vault_token_fabric(username=user, vault_id=vault_id) # expired vault token
    headers = {
        "Authorization": f'Bearer {b_header['Authorization']}',
        "Vault": v_token
    }
        
    url = url.format(vault_id=vault_id)
    response = await client.post(
        url=url,
        headers=headers,
        json=payload
    )
    
    assert response.status_code == 401
    
@pytest.mark.parametrize(
    "url, payload", VAULT_ACTION_ENPOINTS
)
async def test__vault_actions_with_swapped_tokens__parametrize(
    url: str,
    payload: dict | str,
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    vault_header_fabric: VaultHeaderFabricProtocol
):
    # Creating user
    user = USERNAME
    await user_factory(username=user)
    
    # Create vault for user
    vault_id = await vault_factory(vault_name="Vault", username=user)
    
    # Vault action request
    b_header = await bearer_header_fabric(username=user)
    v_header = await vault_header_fabric(username=user, vault_id=vault_id)
    headers = {
        "Authorization": v_header['Vault'],             # changed place of tokens
        "Vault": f'Bearer {f'Bearer {b_header['Authorization']}'}'  # changed place of tokens
    }   
    url = url.format(vault_id=vault_id)
    response = await client.post(
        url=url,
        headers=headers,
        json=payload
    )
    
    assert response.status_code == 401
