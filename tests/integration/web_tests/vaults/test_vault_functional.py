from datetime import timedelta, timezone, datetime
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
import base64

from backend.dao.vaultDao import VaultDao, VaultFields
from backend.dao.session_dao import SessionDao, SessionType

from backend.schemas.vaults import EncryptedUserVault, VaultData
from backend.services.jwt_service import JWT_Service
from backend.services.secrets import DekFernet
from tests.integration.types import (
    SetBearerCookieProtocol,
    SetVaultCookieProtocol,
    UserFabricProtocol, 
    VaultFabricProtocol,
)
from backend.core.settings import get_test_variables
from backend.password_manager.core.crypto import (
    derive_key,
    decrypt_dek
)


T = get_test_variables()  # Test Variables


async def test__create_vault__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    db_session: AsyncSession,
    set_bearer_cookie: SetBearerCookieProtocol,
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    
    json_data = {
        "vault_name": T.TEST_VAULT_NAME,
        "vault_master_password": T.TEST_VAULT_PASSWORD
    }
    await set_bearer_cookie(u_client=client)
    response = await client.post(
        url='/web/vaults/create',
        json=json_data
    )
    assert response.status_code == 201
    response_data = response.json()
    created_vault_id = response_data['data']['vault_id']
    
    vault_dao = VaultDao(session=db_session)
    vault = await vault_dao.get_vault_by_field(field=VaultFields.NAME, value=T.TEST_VAULT_NAME, user_id=user.id)
    assert vault is not None
    assert vault.id == created_vault_id
    


async def test__create_duplicate_vault__409(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    db_session: AsyncSession,
    set_bearer_cookie: SetBearerCookieProtocol,
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    
    json_data = {
        "vault_name": T.TEST_VAULT_NAME,
        "vault_master_password": T.TEST_VAULT_PASSWORD
    }
    await set_bearer_cookie(u_client=client)
    response = await client.post(
        url='/web/vaults/create',
        json=json_data
    )
    assert response.status_code == 201
    
    # Duplicate request
    response = await client.post(
        url='/web/vaults/create',
        json=json_data
    )
    assert response.status_code == 409
    
    vault_dao = VaultDao(session=db_session)
    user_vaults = await vault_dao.get_user_vaults(user_id=user.id)
    assert len(user_vaults) == 1


async def test__get_vaults__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
):
    def _validate_vaults(v_list: list[VaultData]):
        for v in v_list:
            VaultData.model_validate(v)
            
    username_1 = T.TEST_USERNAME + '_1' 
    username_2 = T.TEST_USERNAME + '_2' 
    user_1 = await user_factory(username=username_1)
    user_2 = await user_factory(username=username_2)
    
    v_1 = await vault_factory(
        vault_name="Vault_1",
        username=username_1
    )
    v_2 = await vault_factory(
        vault_name="Vault_2",
        username=username_2
    )
    v_3 = await vault_factory(
        vault_name="Vault_3",
        username=username_2
    )
    
    # For user №1    
    await set_bearer_cookie(u_client=client, username=username_1)
    response = await client.get(
        url='/web/vaults',
    )
    assert response.status_code == 200
    vaults_list = response.json()['data']
    assert len(vaults_list) == 1
    _validate_vaults(v_list=vaults_list)
    
    # For user №2
    client.cookies.clear()
    await set_bearer_cookie(u_client=client, username=username_2)    
    response = await client.get(
        url='/web/vaults',
    )
    assert response.status_code == 200
    vaults_list = response.json()['data']
    assert len(vaults_list) == 2
    _validate_vaults(v_list=vaults_list)

async def test__get_vault_info__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie: SetVaultCookieProtocol
):    
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    
    vault = await vault_factory(
        vault_name="Vault_1",
        username=username
    )
    
    await set_bearer_cookie(u_client=client, username=username)
    await set_vault_cookie(u_client=client, vault_id=vault.id)
    response = await client.get(
        url=f'/web/vaults/{vault.id}/info',
    )
    assert response.status_code == 200
    vault_data = response.json()['data']
    VaultData.model_validate(vault_data)


async def test__delete_vault__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    db_session: AsyncSession,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie:SetVaultCookieProtocol,
):
    username = T.TEST_USERNAME 
    user = await user_factory(username=username)
    vault = await vault_factory(
        vault_name=T.TEST_VAULT_NAME,
        username=username
    )
    
    await set_bearer_cookie(u_client=client)
    await set_vault_cookie(u_client=client, vault_id=vault.id)
    response = await client.post(
        url=f'/web/vaults/{vault.id}/delete',
    )
    assert response.status_code == 200
    
    db_session.expunge_all()
    
    vault_dao = VaultDao(session=db_session)
    deleted_vault = await vault_dao.get_vault_by_field(field=VaultFields.ID, value=vault.id, user_id=user.id)
    assert deleted_vault is None # Asserting vault was deleted
    
    
async def test__rename_vault__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    db_session: AsyncSession,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie:SetVaultCookieProtocol,
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    vault = await vault_factory(
        vault_name=T.TEST_VAULT_NAME,
        username=username
    )
    assert vault.name == T.TEST_VAULT_NAME
    old_version = vault.version

    # Request to rename vault
    await set_bearer_cookie(u_client=client)
    await set_vault_cookie(u_client=client, vault_id=vault.id)
    new_vault_name = "New name"    
    response = await client.post(
        url=f'/web/vaults/{vault.id}/rename',
        json=new_vault_name
    )
    assert response.status_code == 200
    
    await db_session.refresh(vault)
    
    assert vault is not None
    assert vault.name == new_vault_name
    assert vault.version == old_version + 1
    
async def test__change_pin_vault__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    db_session: AsyncSession,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie:SetVaultCookieProtocol,
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    vault = await vault_factory(
        vault_name=T.TEST_VAULT_NAME,
        username=username
    )
    old_pinned = vault.pinned
    
    # Request to change-pin vault
    await set_bearer_cookie(u_client=client)
    await set_vault_cookie(u_client=client, vault_id=vault.id)
    response = await client.post(
        url=f'/web/vaults/{vault.id}/change-pin',
    )
    assert response.status_code == 200
    
    await db_session.refresh(vault)
    
    assert vault.pinned != old_pinned

async def test__download_vault__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    db_session: AsyncSession,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie:SetVaultCookieProtocol,
):
    username = T.TEST_USERNAME 
    user = await user_factory(username=username)
    vault = await vault_factory(
        vault_name=T.TEST_VAULT_NAME,
        username=username
    )
    await set_bearer_cookie(u_client=client)
    await set_vault_cookie(u_client=client, vault_id=vault.id)
    response = await client.post(
        url=f'/web/vaults/{vault.id}/download',
    )
    assert response.status_code == 200
    response_json = response.json()
    encrypted_vault = EncryptedUserVault.model_validate(response_json)
    
    assert vault.id == encrypted_vault.id
    assert vault.name == encrypted_vault.name
    assert vault.salt == encrypted_vault.salt
    assert base64.urlsafe_b64decode(vault.encrypted_dek) == base64.urlsafe_b64decode(encrypted_vault.encrypted_dek)
    assert vault.version == encrypted_vault.version
    
async def test__vault_status__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie:SetVaultCookieProtocol,
):
    username = T.TEST_USERNAME 
    user = await user_factory(username=username)
    vault = await vault_factory(
        vault_name=T.TEST_VAULT_NAME,
        username=username
    )
    
    await set_bearer_cookie(u_client=client)
    await set_vault_cookie(u_client=client, vault_id=vault.id)
    response = await client.post(
        url=f'/web/vaults/{vault.id}/status',
    )
    assert response.status_code == 200
    response_json = response.json()
    assert response_json['detail'] == 'Vault session is active'

async def test__unlock_vault__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    set_bearer_cookie: SetBearerCookieProtocol,
    db_session: AsyncSession,
    jwt_service: JWT_Service,
    dek_fernet: DekFernet
):
    username = T.TEST_USERNAME 
    user = await user_factory(username=username)
    vault = await vault_factory(
        vault_name=T.TEST_VAULT_NAME,
        username=username
    )

    await set_bearer_cookie(u_client=client)    
    response = await client.post(
        url=f'/web/vaults/{vault.id}/unlock',
        json=T.TEST_VAULT_PASSWORD
    )
    assert response.status_code == 200
    vault_token = response.cookies.get('vault_token')
    assert vault_token is not None
    
    token_data = jwt_service.verify_vault_token(vault_token)
    
    session_dao = SessionDao(session=db_session)
    session = await session_dao.get_session(session_id=token_data.sid)
    assert session is not None
    
    assert int(token_data.sub) == user.id == vault.user_id == session.user_id
    assert session.vault_id == vault.id
    token_dek = dek_fernet.decrypt_dek(token_data.encrypted_dek)
    kek = derive_key(master_password=T.TEST_VAULT_PASSWORD, salt_b64=vault.salt)
    server_dek = decrypt_dek(kek=kek, encrypted_dek=vault.encrypted_dek)
    assert token_dek == server_dek
    assert session.is_active == True
    assert session.type == SessionType.VAULT
    assert session.expires_at > (
        datetime.now(timezone.utc) 
        + timedelta(minutes=jwt_service.vault_expire - 1) 
    )


