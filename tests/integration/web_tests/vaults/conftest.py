from datetime import timedelta, datetime, timezone
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.settings import get_test_variables
from backend.dao.session_dao import SessionDao
from backend.dao.userDao import UserDao
from backend.schemas.api import (
    LoginRequest, 
    CreateVaultDataRequest
)
from backend.schemas.db_schema import SessionType, UserFields
from backend.services.jwt_service import JWT_Service
from tests.integration.types import BearerTokenFabricProtocol, SetBearerCookieProtocol


T = get_test_variables() # Test Variables






@pytest_asyncio.fixture
async def vault_factory(
    client: AsyncClient,
    set_bearer_cookie: SetBearerCookieProtocol
    ):
    async def _login_user__and__create_vault(vault_name: str, username: str, password: str = T.TEST_USER_PASSWORD):
        new_client = await set_bearer_cookie(u_client=client, username=username, password=password)
        response = await new_client.post(
            url='/web/vaults/create',
            json={
                "vault_name": vault_name,
                "vault_master_password": 'test'
            }
        )
        assert response.status_code == 201
        client.cookies.clear()
        
        vault_id: int = response.json()['vault_id']
        return vault_id
            
    return _login_user__and__create_vault



@pytest_asyncio.fixture
async def vault_token_fabric(client: AsyncClient, bearer_token_fabric: BearerTokenFabricProtocol):
    async def _get_vault_token(username: str, vault_id: int, password: str = T.TEST_USER_PASSWORD):
        bearer_token = await bearer_token_fabric(username=username, password=password)
        client.cookies.set('bearer_token', bearer_token)        
        response = await client.post(
            url=f"/web/vaults/{vault_id}/unlock",
            json='test'
        )
        assert response.status_code == 200
        
        vault_token = response.cookies.get('vault_token')
        assert vault_token is not None
        return vault_token
        
        
    return _get_vault_token


@pytest_asyncio.fixture
async def expired_vault_token_fabric(
    db_session: AsyncSession,
    jwt_service: JWT_Service
):
    async def _expired_vault_token_fabric(username: str, vault_id: int):
        session_dao = SessionDao(session=db_session)
        user_dao = UserDao(session=db_session)
        user = await user_dao.get_user_by_field(field=UserFields.USERNAME, value=username)
        assert user is not None
        user_id = user.id
        expires = datetime.now(timezone.utc) - timedelta(minutes=1)
        vault_session = await session_dao.create_session(user_id=user_id, expires_at=expires, type=SessionType.VAULT, vault_id=vault_id)
        token_data = jwt_service.create_vault_token_data(
            user_id=user_id,
            vault_session_id=vault_session.id,
            expires=expires,
            dek=b'some dek'
        )
        vault_token = jwt_service.create_token(data=token_data)
        await db_session.commit()
        return vault_token.token
    return _expired_vault_token_fabric

