from httpx import AsyncClient

from backend.schemas.vaults import VaultData
from tests.api_tests.types import (
    UserFabricProtocol, 
    VaultFabricProtocol,
    BearerFabricProtocol,
    BearerHeaderFabricProtocol,
    VaultBearerHeadersFabricProtocol
)

USERNAME = 'username'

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
    bearer_header_fabric: BearerHeaderFabricProtocol,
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

async def test__rename_vault_without_vault_token__401(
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
        url=f'/api/vaults/{vault_id}',
        headers=header,
        json='New name'
    )
    assert response.status_code == 401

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
    
    

    