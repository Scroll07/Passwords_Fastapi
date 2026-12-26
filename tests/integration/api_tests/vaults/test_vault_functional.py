from datetime import timedelta, timezone, datetime


from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
import pytest
import base64

from backend.dao.vaultDao import VaultDao, VaultFields
from backend.dao.userDao import UserDao, UserFields
from backend.dao.session_dao import SessionDao, SessionType
from backend.schemas.server_requests import (
    CreateVaultDataRequest,
)
from backend.schemas.statuses import PullStatuses, PushStatuses
from backend.schemas.vaults import EncryptedUserVault, VaultData
from backend.services.jwt_service import JWT_Service
from backend.services.secrets import DekFernet
from tests.integration.types import (
    UserFabricProtocol, 
    VaultFabricProtocol,
    BearerHeaderFabricProtocol,
    VaultHeaderFabricProtocol,
    VaultBearerHeadersFabricProtocol,
    ExpiredVaultTokenFabricProtocol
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
    bearer_header_fabric: BearerHeaderFabricProtocol,
    db_session: AsyncSession
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    
    header = await bearer_header_fabric(username=username)
    json_data = CreateVaultDataRequest(
        name=T.TEST_VAULT_NAME,
        salt=T.TEST_VAULT_SALT,
        encrypted_dek=T.TEST_VAULT_ENCRYPTED_DEK
    ).model_dump()
    response = await client.post(
        url='/api/vaults/create',
        headers=header,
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
    bearer_header_fabric: BearerHeaderFabricProtocol,
    db_session: AsyncSession
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    
    header = await bearer_header_fabric(username=username)
    json_data = CreateVaultDataRequest(
        name=T.TEST_VAULT_NAME,
        salt=T.TEST_VAULT_SALT,
        encrypted_dek=T.TEST_VAULT_ENCRYPTED_DEK
    ).model_dump()
    response = await client.post(
        url='/api/vaults/create',
        headers=header,
        json=json_data
    )
    assert response.status_code == 201
    
    # Duplicate request
    response = await client.post(
        url='/api/vaults/create',
        headers=header,
        json=json_data
    )
    assert response.status_code == 409
    
    vault_dao = VaultDao(session=db_session)
    user_vaults = await vault_dao.get_user_vaults(user_id=user.id)
    assert len(user_vaults) == 1


async def test__create_vault_with_wrong_salt__422(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    
    header = await bearer_header_fabric(username=username)
    json_data = {
        "name": T.TEST_VAULT_NAME,
        "salt": 'Wrong salt',                       # Wrong salt
        "encrypted_dek": T.TEST_VAULT_ENCRYPTED_DEK  
    }
    response = await client.post(
        url='/api/vaults/create',
        headers=header,
        json=json_data
    )
    assert response.status_code == 422
    
async def test__create_vault_with_wrong_dek__422(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
):
    username = T.TEST_USERNAME 
    user = await user_factory(username=username)
    
    header = await bearer_header_fabric(username=username)
    json_data = {
        "name": T.TEST_VAULT_NAME,
        "salt": T.TEST_VAULT_SALT,
        "encrypted_dek": "Wrong encrypted dek"  # Wrong encrypted dek
    }
    response = await client.post(
        url='/api/vaults/create',
        headers=header,
        json=json_data
    )
    assert response.status_code == 422


async def test__get_vaults__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol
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
    header = await bearer_header_fabric(username=username_1)
    response = await client.get(
        url='/api/vaults',
        headers=header
    )
    assert response.status_code == 200
    vaults_list = response.json()['data']
    assert len(vaults_list) == 1
    _validate_vaults(v_list=vaults_list)
    
    # For user №2    
    header = await bearer_header_fabric(username=username_2)
    response = await client.get(
        url='/api/vaults',
        headers=header
    )
    assert response.status_code == 200
    vaults_list = response.json()['data']
    assert len(vaults_list) == 2
    _validate_vaults(v_list=vaults_list)
    

async def test__delete_vault__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    vault_bearer_headers_fabric: VaultBearerHeadersFabricProtocol,
    db_session: AsyncSession
):
    username = T.TEST_USERNAME 
    user = await user_factory(username=username)
    vault = await vault_factory(
        vault_name=T.TEST_VAULT_NAME,
        username=username
    )
    
    headers = await vault_bearer_headers_fabric(
        username=username,
        vault_id=vault.id
    )
    response = await client.post(
        url=f'/api/vaults/{vault.id}/delete',
        headers=headers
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
    vault_bearer_headers_fabric: VaultBearerHeadersFabricProtocol,
    db_session: AsyncSession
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
    headers = await vault_bearer_headers_fabric(
        username=username,
        vault_id=vault.id
    )
    new_vault_name = "New name"    
    response = await client.post(
        url=f'/api/vaults/{vault.id}/rename',
        headers=headers,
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
    vault_bearer_headers_fabric: VaultBearerHeadersFabricProtocol,
    db_session: AsyncSession
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    vault = await vault_factory(
        vault_name=T.TEST_VAULT_NAME,
        username=username
    )
    old_pinned = vault.pinned
    
    # Request to change-pin vault
    headers = await vault_bearer_headers_fabric(
        username=username,
        vault_id=vault.id
    )
    response = await client.post(
        url=f'/api/vaults/{vault.id}/change-pin',
        headers=headers,
    )
    assert response.status_code == 200
    
    await db_session.refresh(vault)
    
    assert vault.pinned != old_pinned

async def test__download_vault__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    vault_bearer_headers_fabric: VaultBearerHeadersFabricProtocol,
    db_session: AsyncSession
):
    username = T.TEST_USERNAME 
    user = await user_factory(username=username)
    vault = await vault_factory(
        vault_name=T.TEST_VAULT_NAME,
        username=username
    )
    
    headers = await vault_bearer_headers_fabric(
        username=username,
        vault_id=vault.id
    )
    response = await client.post(
        url=f'/api/vaults/{vault.id}/download',
        headers=headers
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
    vault_bearer_headers_fabric: VaultBearerHeadersFabricProtocol,
):
    username = T.TEST_USERNAME 
    user = await user_factory(username=username)
    vault = await vault_factory(
        vault_name=T.TEST_VAULT_NAME,
        username=username
    )
    
    headers = await vault_bearer_headers_fabric(
        username=username,
        vault_id=vault.id
    )
    response = await client.post(
        url=f'/api/vaults/{vault.id}/status',
        headers=headers
    )
    assert response.status_code == 200
    response_json = response.json()
    assert response_json['detail'] == 'Vault session is active'

async def test__unlock_vault__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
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
    
    headers = await bearer_header_fabric(username=username)
    response = await client.post(
        url=f'/api/vaults/{vault.id}/unlock',
        headers=headers,
        json=T.TEST_VAULT_PASSWORD
    )
    assert response.status_code == 200
    vault_token = response.json().get('data').get('vault_token').get('token')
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



@pytest.mark.asyncio
@pytest.mark.parametrize(
    (
        "create_existing_vault",
        "use_existing_id",
        "payload_overrides",
        "expected_code",
        "expected_status",
        "check_db_updated",
    ),
    [
        pytest.param(
            False,
            False,
            {"id": None, "version": 1, "force": False},
            200,
            PushStatuses.CREATED,
            True,
            id="create_new_vault_ok",
        ),
        pytest.param(
            True,
            False,
            {"id": None, "name": T.TEST_VAULT_NAME},
            409,
            None,
            False,
            id="create_duplicate_name_409",
        ),
        pytest.param(
            False,
            False,
            {"id": 999999},
            404,
            PushStatuses.NOT_FOUND,
            False,
            id="update_not_found_404",
        ),
        pytest.param(
            True,
            True,
            {"version": 1, "force": False},
            200,
            PushStatuses.UP_TO_DATE,
            False,
            id="update_up_to_date_200",
        ),
        pytest.param(
            True,
            True,
            {"version": 0, "force": False},
            409,
            PushStatuses.OUTDATED,
            False,
            id="update_outdated_409",
        ),
        pytest.param(
            True,
            True,
            {"version": 2, "entries": 5, "encrypted_passwords": "updated_data", "force": False},
            200,
            PushStatuses.PUSHED,
            True,
            id="update_newer_version_ok",
        ),
        pytest.param(
            True,
            True,
            {"version": 0, "entries": 3, "encrypted_passwords": "forced_data", "force": True},
            200,
            PushStatuses.PUSHED,
            True,
            id="update_force_outdated_ok",
        ),
        pytest.param(
            False,
            False,
            {"name": None},
            422,
            None,
            False,
            id="invalid_payload_422",
        ),
    ],
)
async def test__push_vault(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    db_session: AsyncSession,
    # ========================= #
    create_existing_vault: bool,
    use_existing_id: bool,
    payload_overrides: dict,
    expected_code: int,
    expected_status: PushStatuses | None,
    check_db_updated: bool,
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)

    existing_vault = None
    if create_existing_vault:
        existing_vault = await vault_factory(
            vault_name=T.TEST_VAULT_NAME,
            username=username
        )

    json_data = {
        "id": existing_vault.id if (use_existing_id and existing_vault) else None,
        "name": T.TEST_VAULT_NAME,
        "entries": 0,
        "salt": T.TEST_VAULT_SALT,
        "encrypted_dek": T.TEST_VAULT_ENCRYPTED_DEK,
        "encrypted_passwords": "",
        "version": 1,
        "force": False,
        **payload_overrides,
    }

    headers = await bearer_header_fabric(username=username)
    response = await client.post(
        url="/api/vaults/push",
        headers=headers,
        json=json_data,
    )

    assert response.status_code == expected_code
    body = response.json()

    if expected_status is not None:
        assert body["data"]["status"] == expected_status

    if check_db_updated:
        vault_dao = VaultDao(session=db_session)

        vaults = await vault_dao.get_user_vaults(user_id=user.id)
        assert len(vaults) == 1

        vault = vaults[0]
        assert vault.id == body["data"]["vault_id"]
        assert vault.name == json_data["name"]
        assert vault.entries == json_data["entries"]
        assert vault.salt == json_data["salt"]
        assert vault.encrypted_passwords == json_data["encrypted_passwords"]
        assert vault.version == json_data["version"]

@pytest.mark.asyncio
@pytest.mark.parametrize(
    (
        "create_existing_vault",
        "vault_id_override",
        "payload_overrides",
        "expected_code",
        "expected_status",
        "expect_vault_data",
    ),
    [
        pytest.param(
            True,
            None,
            {"version": None, "force": False},
            200,
            PullStatuses.PULLED,
            True,
            id="pull_initial_version_none_ok",
        ),
        pytest.param(
            True,
            None,
            {"version": 0, "force": False},
            200,
            PullStatuses.PULLED,
            True,
            id="pull_outdated_local_version_ok",
        ),
        pytest.param(
            False,
            404,
            {"version": None, "force": False},
            404,
            PullStatuses.NOT_FOUND,
            False,
            id="pull_vault_not_found_404",
        ),
        pytest.param(
            True,
            None,
            {"version": 1, "force": False},
            200,
            PullStatuses.UP_TO_DATE,
            False,
            id="pull_up_to_date_200",
        ),
        pytest.param(
            True,
            None,
            {"version": 1000, "force": False},
            409,
            PullStatuses.LOCAL_AHEAD,
            False,
            id="pull_local_ahead_409",
        ),
        pytest.param(
            True,
            None,
            {"version": 1000, "force": True},
            200,
            PullStatuses.PULLED,
            True,
            id="pull_force_local_ahead_ok",
        ),
        pytest.param(
            True,
            None,
            {"version": "invalid"},
            422,
            None,
            False,
            id="pull_invalid_payload_422",
        ),
    ],
)
async def test__pull_vault(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    db_session: AsyncSession,
    create_existing_vault: bool,
    vault_id_override: int | None,
    payload_overrides: dict,
    expected_code: int,
    expected_status: PullStatuses | None,
    expect_vault_data: bool,
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)

    existing_vault = None
    if create_existing_vault:
        existing_vault = await vault_factory(
            username=user.username,
            vault_name=T.TEST_VAULT_NAME,
        )

    vault_id = vault_id_override if vault_id_override is not None else existing_vault.id # type: ignore

    json_data = {
        "version": None,
        "force": False,
        **payload_overrides,
    }

    headers = await bearer_header_fabric(username=username)
    response = await client.post(
        url=f"/api/vaults/{vault_id}/pull",
        headers=headers,
        json=json_data,
    )

    assert response.status_code == expected_code
    body = response.json()

    if expected_status is not None:
        assert body["data"]["status"] == expected_status

        if expect_vault_data:
            expected_vault_data = EncryptedUserVault.model_validate(
                existing_vault, strict=False
            ).model_dump(mode="json")
            assert body["data"]["vault_data"] == expected_vault_data
        else:
            assert body["data"]["vault_data"] is None