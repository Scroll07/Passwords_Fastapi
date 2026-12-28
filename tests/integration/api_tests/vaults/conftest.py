from datetime import timedelta, datetime, timezone
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.settings import get_test_variables
from backend.dao.session_dao import SessionDao
from backend.dao.userDao import UserDao
from backend.dao.vaultDao import VaultDao, VaultFields
from backend.dao.userDao import UserDao, UserFields
from backend.schemas.db_schema import SessionType, UserFields
from backend.schemas.server_requests import CreateVaultDataRequest, LoginRequest
from backend.services.jwt_service import JWT_Service
from tests.integration.types import BearerHeaderFabricProtocol


T = get_test_variables() # Test Variables






@pytest_asyncio.fixture
async def vault_factory(
    client: AsyncClient,
    db_session: AsyncSession
    ):
    async def _login_user__and__create_vault(username: str, vault_name: str = T.TEST_VAULT_NAME, password: str = T.TEST_USER_PASSWORD):
        data = LoginRequest(username=username, password=password)
        response = await client.post(
            url="/api/login",
            json=data.model_dump()
        )
        assert response.status_code == 200
        
        response_data = response.json()
        bearer_token = response_data['data']['bearer_token']['token']
        assert bearer_token is not None
    
        data = CreateVaultDataRequest(
            name=vault_name,
            salt='m9Go55kH3CtBbd6ju0fqSQ==', # real salt
            encrypted_dek='gAAAAABrDy60ks3DrCuclBFVd0j58puh84nnLBN6w6EfXX_MP9Z8FYWCcJyXRFwBTreBsNnT1iXWWuyngSABDy8NeJFJY8GKKTUmuXvC9NEcLCaq5YgyuRM_hl0Svw_gJsyomBV7CQJt'
        )   # real encrypted dek from salt (master_password = 'test')
        response = await client.post(
            url='/api/vaults/create',
            headers={"Authorization": f"Bearer {bearer_token}"},
            json=data.model_dump()
        )
        assert response.status_code == 201
        vault_id: int = response.json()['data']['vault_id']
        
        user_dao = UserDao(session=db_session)
        user = await user_dao.get_user_by_field(field=UserFields.USERNAME, value=username)
        assert user is not None
        vault_dao = VaultDao(session=db_session)
        vault = await vault_dao.get_vault_by_field(field=VaultFields.ID, value=vault_id, user_id=user.id)
        assert vault is not None
        return vault
            
    return _login_user__and__create_vault



@pytest_asyncio.fixture
async def vault_header_fabric(client: AsyncClient, bearer_header_fabric: BearerHeaderFabricProtocol):
    async def _get_vault_header(username: str, vault_id: int, password: str = T.TEST_USER_PASSWORD):
        header = await bearer_header_fabric(username=username, password=password)
        response = await client.post(
            url=f"/api/vaults/{vault_id}/unlock",
            headers=header,
            json=T.TEST_VAULT_PASSWORD
        )
        assert response.status_code == 200
        
        response_data = response.json()
        vault_token = response_data['data']['vault_token']['token']
        assert vault_token is not None
        
        vault_header = {'Vault': vault_token}
        return vault_header
        
    return _get_vault_header

@pytest_asyncio.fixture
async def vault_bearer_headers_fabric(client: AsyncClient, bearer_header_fabric: BearerHeaderFabricProtocol):
    async def _get_vault_bearer_headers(username: str, vault_id: int, password: str = T.TEST_USER_PASSWORD):
        headers = await bearer_header_fabric(username=username, password=password)
        response = await client.post(
            url=f"/api/vaults/{vault_id}/unlock",
            headers=headers,
            json=T.TEST_VAULT_PASSWORD
        )
        assert response.status_code == 200
        
        response_data = response.json()
        vault_token = response_data['data']['vault_token']['token']
        assert vault_token is not None
        
        headers['Vault'] = vault_token
        return headers
        
    return _get_vault_bearer_headers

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