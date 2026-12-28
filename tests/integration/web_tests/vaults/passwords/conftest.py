from datetime import timedelta, datetime, timezone
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.settings import get_test_variables
from backend.dao.session_dao import SessionDao
from backend.dao.userDao import UserDao
from backend.dao.vaultDao import VaultDao, VaultFields
from backend.schemas.db_schema import SessionType, UserFields
from backend.services.jwt_service import JWT_Service
from tests.integration.types import BearerTokenFabricProtocol, SetBearerCookieProtocol, SetVaultCookieProtocol, UserFabricProtocol, VaultFabricProtocol
from backend.password_manager.core.crypto import (
    derive_key,
    decrypt_dek,
    decrypt_vault_passwords
)
from backend.password_manager.schemas.passwords import Password


T = get_test_variables() # Test Variables






@pytest_asyncio.fixture
async def password_factory(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    vault_factory: VaultFabricProtocol,
    db_session: AsyncSession,
    set_bearer_cookie: SetBearerCookieProtocol,
    set_vault_cookie:SetVaultCookieProtocol,
    ):
    async def _create_password_entry(
        p_service: str,
        p_username: str,
        p_password: str,
        p_note: str,
        p_gen: bool,
        username: str = T.TEST_USERNAME, 
        password: str = T.TEST_USER_PASSWORD,
        vault_name: str = T.TEST_VAULT_NAME
        ):
        user = await user_factory(username=username, password=password)
        vault = await vault_factory(vault_name=vault_name, username=username, password=password)
        old_version = vault.version
        # Request
        json_data = {
            "pas_data": {
            "service": p_service,
            "username": p_username,
            "password":p_password,
            "note": p_note,
            },
            "gen": p_gen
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
        assert vault.encrypted_passwords != ''
        assert vault.version == old_version + 1
        assert vault.entries == 1
        passwords = decrypt_vault_passwords(encrypted_passwords=vault.encrypted_passwords, key=dek).passwords
        assert len(passwords) == 1
        p = Password.model_validate(passwords[0])
        assert p.service == p_service
        assert p.username == p_username
        assert p.password == p_password
        assert p.note == p_note
        
        return vault
    return _create_password_entry