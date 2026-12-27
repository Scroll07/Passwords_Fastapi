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
    decrypt_dek,
    decrypt_vault_passwords
)
from backend.password_manager.schemas.passwords import Password
from tests.integration.types import PasswordFactoryProtocol

T = get_test_variables()  # Test Variables



async def test__add_password__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    db_session: AsyncSession,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie:SetVaultCookieProtocol,
):
    username = T.TEST_USERNAME
    user = await user_factory(username=username)
    vault = await vault_factory(vault_name=T.TEST_VAULT_NAME, username=username)
    old_version = vault.version
    
    # Request
    _service = "Test Service"
    _username = "Test Username"
    _password = "Test Password"
    _note = "Test note"
    json_data = {
        "pas_data": {
        "service": _service,
        "username": _username,
        "password":_password,
        "note": _note,
        },
        "gen": False
    }
    await set_bearer_cookie(u_client=client)
    await set_vault_cookie(u_client=client, vault_id=vault.id)
    response = await client.post(
        url=f"/web/vaults/{vault.id}/passwords/add",
        json=json_data
    )
    assert response.status_code == 201
    
    kek = derive_key(master_password=T.TEST_VAULT_PASSWORD, salt_b64=vault.salt)
    dek = decrypt_dek(kek=kek, encrypted_dek=vault.encrypted_dek)
    
    await db_session.refresh(vault)
    assert vault.version == old_version + 1
    assert vault.entries == 1
    assert vault.encrypted_passwords != ''
    passwords = decrypt_vault_passwords(encrypted_passwords=vault.encrypted_passwords, key=dek).passwords
    assert len(passwords) == 1
    p = Password.model_validate(passwords[0])
    assert p.service == _service
    assert p.username == _username
    assert p.password == _password
    assert p.note == _note
    
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.parametrize(
    "overrides, gen, expected_status",
    [
        pytest.param({}, False, 201, id="valid_all_fields"),
        pytest.param({"password": ""}, True, 201, id="gen_true_empty_password"),
        pytest.param({"note": ""}, False, 201, id="empty_note"),
        pytest.param(
            {"service": "  Test Service  ", "username": "  Test Username  ", "note": "  Test note  "},
            False,
            201,
            id="strip_spaces",
        ),
        pytest.param({"password": "  Test Password  "}, False, 201, id="keep_password_spaces"),
        pytest.param({"service": ""}, False, 422, id="empty_service"),
        pytest.param({"service": "   "}, False, 422, id="spaces_only_service"),
        pytest.param({"username": ""}, False, 422, id="empty_username"),
        pytest.param({"password": ""}, False, 422, id="empty_password_gen_false"),
        pytest.param({"service": "a" * 129}, False, 422, id="service_too_long"),
        pytest.param({"username": "a" * 129}, False, 422, id="username_too_long"),
        pytest.param({"password": "a" * 257}, False, 422, id="password_too_long"),
        pytest.param({"note": "a" * 1001}, False, 422, id="note_too_long"),
    ],
)
async def test__add_password__parametrize(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    db_session: AsyncSession,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie: SetVaultCookieProtocol,
    #===============#
    overrides: dict,
    gen: bool,
    expected_status: int,
):
    username = T.TEST_USERNAME
    password = T.TEST_USER_PASSWORD
    vault_name = T.TEST_VAULT_NAME

    await user_factory(username=username, password=password)
    vault = await vault_factory(vault_name=vault_name, username=username, password=password)

    pas_data = {
        "service": "Test Service",
        "username": "Test Username",
        "password": "Test Password",
        "note": "Test note",
        **overrides,
    }
    json_data = {
        "pas_data": pas_data,
        "gen": gen,
    }

    await set_bearer_cookie(u_client=client)
    await set_vault_cookie(u_client=client, vault_id=vault.id)

    response = await client.post(
        url=f"/web/vaults/{vault.id}/passwords/add",
        json=json_data,
    )
    assert response.status_code == expected_status

    await db_session.refresh(vault)
    kek = derive_key(master_password=T.TEST_VAULT_PASSWORD, salt_b64=vault.salt)
    dek = decrypt_dek(kek=kek, encrypted_dek=vault.encrypted_dek)

    if expected_status == 201:
        assert vault.encrypted_passwords != ""
        passwords = decrypt_vault_passwords(
            encrypted_passwords=vault.encrypted_passwords, key=dek
        ).passwords
        assert len(passwords) == 1

        p = Password.model_validate(passwords[0])
        assert p.service == pas_data["service"].strip()
        assert p.username == pas_data["username"].strip()
        assert p.note == pas_data["note"].strip()

        if gen:
            assert p.password != ""
        else:
            assert p.password == pas_data["password"]
    else:
        if vault.encrypted_passwords:
            passwords = decrypt_vault_passwords(
                encrypted_passwords=vault.encrypted_passwords, key=dek
            ).passwords
            assert len(passwords) == 0



@pytest.mark.parametrize(
    "payload, expected_status, expected_count",
    [
        pytest.param({"get_all": True}, 200, 1, id="get_all_true"),
        pytest.param(
            {"service": "Test Service", "strict": True}, 200, 1, id="strict_exact_match"
        ),
        pytest.param(
            {"service": "Test", "strict": False}, 200, 1, id="partial_match_non_strict"
        ),
        pytest.param(
            {"service": "Test", "strict": True}, 200, 0, id="partial_match_strict_not_found"
        ),
        pytest.param(
            {"service": "Unknown", "strict": False}, 200, 0, id="unknown_service_not_found"
        ),
    ],
)
async def test__get_passwords__parametrize(
    client: AsyncClient,
    password_factory: PasswordFactoryProtocol,
    #============#
    payload: dict,
    expected_status: int,
    expected_count: int,
):
    vault = await password_factory(
        p_service="Test Service",
        p_username="Test Username",
        p_password="Test Password",
        p_note="Test note",
        p_gen=False,
    )

    response = await client.post(
        url=f"/web/vaults/{vault.id}/passwords/get",
        json=payload,
    )
    assert response.status_code == expected_status

    if expected_status == 200:
        data = response.json()["data"]
        # Учитываем response_model=ApiResponse[list[Password] | Password]
        items = data if isinstance(data, list) else [data]
        assert len(items) == expected_count
        if expected_count > 0:
            assert items[0]["service"] == "Test Service"
            assert items[0]["username"] == "Test Username"
            assert items[0]["password"] == "Test Password"
            assert items[0]["note"] == "Test note"


@pytest.mark.parametrize(
    "payload, expected_status, expected_remaining",
    [
        pytest.param(
            {"service": "Test Service", "delete_all": False},
            200,
            0,
            id="delete_existing_ok",
        ),
        pytest.param(
            {"service": "Test Service", "delete_all": True},
            200,
            0,
            id="delete_all_ok",
        ),
        pytest.param(
            {"service": "Unknown", "delete_all": False},
            400,
            1,
            id="delete_unknown_not_found",
        ),
        pytest.param(
            {"service": "", "delete_all": False},
            422,
            1,
            id="empty_service_422",
        ),
        pytest.param(
            {"delete_all": False},
            422,
            1,
            id="missing_service_422",
        ),
    ],
)
async def test__delete_password__parametrize(
    client: AsyncClient,
    password_factory: PasswordFactoryProtocol,
    db_session: AsyncSession,
    #============#
    payload: dict,
    expected_status: int,
    expected_remaining: int,
):
    vault = await password_factory(
        p_service="Test Service",
        p_username="Test Username",
        p_password="Test Password",
        p_note="Test note",
        p_gen=False,
    )
    old_vault_version = vault.version
    
    response = await client.post(
        url=f"/web/vaults/{vault.id}/passwords/delete",
        json=payload,
    )
    assert response.status_code == expected_status

    await db_session.refresh(vault)
    if response.status_code == 200:
        assert vault.version == old_vault_version + 1
        assert vault.entries == 0
    kek = derive_key(master_password=T.TEST_VAULT_PASSWORD, salt_b64=vault.salt)
    dek = decrypt_dek(kek=kek, encrypted_dek=vault.encrypted_dek)

    if vault.encrypted_passwords:
        passwords = decrypt_vault_passwords(
            encrypted_passwords=vault.encrypted_passwords, key=dek
        ).passwords
        assert len(passwords) == expected_remaining
    else:
        assert expected_remaining == 0


@pytest.mark.parametrize(
    "payload, expected_status, should_update",
    [
        pytest.param(
            {
                "service": "Test Service",
                "username": "New Username",
                "password": "New Password",
                "note": "New note",
            },
            200,
            True,
            id="update_all_fields_ok",
        ),
        pytest.param(
            {
                "service": "Test Service",
                "username": "New Username",
                "password": "New Password",
            },
            200,
            True,
            id="update_without_note_ok",
        ),
        pytest.param(
            {
                "service": "Unknown Service",
                "username": "New Username",
                "password": "New Password",
                "note": "New note",
            },
            400,
            False,
            id="update_unknown_service_404",
        ),
        pytest.param(
            {
                "service": "Test Service",
                "username": "New Username",
            },
            422,
            False,
            id="missing_required_field_422",
        ),
    ],
)
async def test__update_password__parametrize(
    client: AsyncClient,
    password_factory: PasswordFactoryProtocol,
    db_session: AsyncSession,
    #============#
    payload: dict,
    expected_status: int,
    should_update: bool,
):
    vault = await password_factory(
        p_service="Test Service",
        p_username="Test Username",
        p_password="Test Password",
        p_note="Test note",
        p_gen=False,
    )
    old_version = vault.version
    
    response = await client.post(
        url=f"/web/vaults/{vault.id}/passwords/update",
        json=payload,
    )
    assert response.status_code == expected_status

    await db_session.refresh(vault)
    kek = derive_key(master_password=T.TEST_VAULT_PASSWORD, salt_b64=vault.salt)
    dek = decrypt_dek(kek=kek, encrypted_dek=vault.encrypted_dek)

    passwords = decrypt_vault_passwords(
        encrypted_passwords=vault.encrypted_passwords, key=dek
    ).passwords
    assert len(passwords) == 1
    p = Password.model_validate(passwords[0])

    if should_update:
        assert p.service == payload["service"]
        assert p.username == payload["username"]
        assert p.password == payload["password"]
        assert p.note == payload.get("note", "")
        assert vault.version == old_version + 1
    else:
        assert p.service == "Test Service"
        assert p.username == "Test Username"
        assert p.password == "Test Password"
        assert p.note == "Test note"
