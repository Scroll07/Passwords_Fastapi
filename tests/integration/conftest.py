import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import text
from typing import AsyncIterator
from httpx import AsyncClient, ASGITransport

from main import app
from backend.schemas.jwt import JWTDecodedData
from backend.schemas.db_schema import UserRoles, SessionType, CreateUserInDb
from backend.dao.role_dao import RoleDAO
from backend.models.model import Base, Users
from backend.schemas.api import (
    RegisterRequestData, 
    LoginRequest, 
    CreateVaultDataRequest
)
from tests.integration.api_tests.types import BearerHeaderFabricProtocol
from backend.dependencies import get_db
from backend.api_dependencies import verify_user, verify_refresh_token
from backend.dao.userDao import UserDao
from backend.models.model import Base
from backend.schemas.jwt import JWTDecodedData
from backend.schemas.db_schema import SessionType



TEST_USER_PASSWORD = 'Strong_password_123'
TEST_ENGINE_URL = "postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db"



test_engine = create_async_engine(url=TEST_ENGINE_URL)
test_session = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

@pytest_asyncio.fixture(scope='session', autouse=True)
async def prepare_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    
    yield
    
    await test_engine.dispose()

@pytest_asyncio.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    async with test_session() as session:
        await session.execute(text("TRUNCATE TABLE users, roles, sessions, vaults RESTART IDENTITY CASCADE"))
        await session.commit()
        
        yield session
        
    await test_engine.dispose()
    

@pytest_asyncio.fixture
async def user_factory(client: AsyncClient):
    async def _create_user(username: str, password: str = TEST_USER_PASSWORD):
        data = RegisterRequestData(username=username, password=password, telegram_id=None)
        response = await client.post(
            url="/api/register",
            json=data.model_dump()
        )
        assert response.status_code == 201
    return _create_user

@pytest_asyncio.fixture
async def vault_factory(client: AsyncClient):
    async def _login_user__and__create_vault(vault_name: str, username: str, password: str = TEST_USER_PASSWORD):
        data = LoginRequest(username=username, password=password)
        response = await client.post(
            url="/api/login",
            json=data.model_dump()
        )
        assert response.status_code == 200
        
        response_data = response.json()
        bearer_token = response_data['bearer_token']['token']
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
        
        vault_id: int = response.json()['vault_id']
        return vault_id
            
    return _login_user__and__create_vault

@pytest.fixture
def jwt_bearer_mock_fabric():
    def _jwt_bearer_mock(user_id: int):
        token_data = JWTDecodedData(
            sub=str(user_id),
            sid=123,
            exp=123,
            type=SessionType.BEARER
        )      
        def mock_verify_user():
            return token_data

        app.dependency_overrides[verify_user] = mock_verify_user

        return token_data
    
    yield _jwt_bearer_mock

    app.dependency_overrides.clear()
    
@pytest_asyncio.fixture
async def bearer_header_fabric(client: AsyncClient):
    async def _get_bearer_header(username: str, password: str = TEST_USER_PASSWORD):
        data = LoginRequest(username=username, password=password)
        response = await client.post(
            url="/api/login",
            json=data.model_dump()
        )
        assert response.status_code == 200
        
        response_data = response.json()
        bearer_token = response_data['bearer_token']['token']
        assert bearer_token is not None
        return {'Authorization': f"Bearer {bearer_token}"}
    return _get_bearer_header

@pytest_asyncio.fixture
async def vault_header_fabric(client: AsyncClient, bearer_header_fabric: BearerHeaderFabricProtocol):
    async def _get_vault_header(username: str, vault_id: int, password: str = TEST_USER_PASSWORD):
        header = await bearer_header_fabric(username=username, password=password)
        response = await client.post(
            url=f"/api/vaults/{vault_id}/unlock",
            headers=header,
            json='test'
        )
        assert response.status_code == 200
        
        response_data = response.json()
        vault_token = response_data['vault_token']
        assert vault_token is not None
        
        vault_header = {'Vault': vault_token}
        return vault_header
        
    return _get_vault_header
    
@pytest_asyncio.fixture
async def vault_bearer_headers_fabric(client: AsyncClient, bearer_header_fabric: BearerHeaderFabricProtocol):
    async def _get_vault_bearer_headers(username: str, vault_id: int, password: str = TEST_USER_PASSWORD):
        headers = await bearer_header_fabric(username=username, password=password)
        response = await client.post(
            url=f"/api/vaults/{vault_id}/unlock",
            headers=headers,
            json='test'
        )
        assert response.status_code == 200
        
        response_data = response.json()
        vault_token = response_data['vault_token']
        assert vault_token is not None
        
        headers['Vault'] = vault_token
        return headers
        
    return _get_vault_bearer_headers

@pytest_asyncio.fixture
async def register_test_user(client):
    data = RegisterRequestData(username="test", password="test", telegram_id=129374758)
    response = await client.post(
        url="/api/register",
        json=data.model_dump()
    )
    print(response.json())
    assert response.status_code == 201
    return data

@pytest_asyncio.fixture
async def override_db(db_session):
    async def overrides_get_db():
        return db_session

    
    app.dependency_overrides[get_db] = overrides_get_db 

    yield

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def init_db(db_session: AsyncSession):
    roles_dao = RoleDAO(session=db_session)
        
    roles = await roles_dao.initialize_roles()
    
    await db_session.commit()



@pytest_asyncio.fixture
async def client(override_db, init_db) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


@pytest.fixture
def jwt_bearer_mock(test_user):
    token_data = JWTDecodedData(
            sub=str(test_user.id),
            sid=123,
            exp=123,
            type=SessionType.BEARER
        )
    def mock_verify_user():
        return token_data

    app.dependency_overrides[verify_user] = mock_verify_user

    yield token_data

    app.dependency_overrides.clear()

@pytest.fixture
def jwt_refresh_mock(test_user):
    token_data = JWTDecodedData(
            sub=str(test_user.id),
            sid=123,
            exp=123,
            type=SessionType.REFRESH
        )
    def mock_verify_user():
        return token_data

    app.dependency_overrides[verify_refresh_token] = mock_verify_user

    yield token_data

    app.dependency_overrides.clear()
    

@pytest_asyncio.fixture
async def test_user(init_db, db_session: AsyncSession) -> Users:
    role_dao = RoleDAO(session=db_session)
    user_role = await role_dao.get_role(role_name=UserRoles.USER)
    assert user_role is not None
    dao = UserDao(db_session)
    user_data = CreateUserInDb(
        username="test",
        password_hash="password_hash",
        telegram_id=987654321
    )
    new_user = await dao.create_user(
        user_data=user_data,
        role_id=user_role.id
    )
    return new_user











