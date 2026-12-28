from typing import AsyncIterator
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.api_dependencies import verify_refresh_token, verify_user
from backend.core.settings import get_test_variables
from backend.dao.role_dao import RoleDAO
from backend.dao.userDao import UserDao, UserFields
from backend.dependencies import get_db
from backend.models.model import Base, Users
from backend.schemas.db_schema import CreateUserInDb, SessionType, UserRoles
from backend.schemas.jwt import JWTDecodedData
from backend.schemas.server_requests import LoginRequest, RegisterRequestData
from backend.services.secrets import verify_password
from main import app
from tests.integration.types import BearerHeaderFabricProtocol


T = get_test_variables()  # Test Variables


test_engine = create_async_engine(url=T.TEST_ENGINE_URL)
test_session = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="session", autouse=True)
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
async def user_factory(
    client: AsyncClient,
    db_session: AsyncSession
    ):
    async def _create_user(username: str, password: str = T.TEST_USER_PASSWORD):
        data = RegisterRequestData(username=username, password=password, telegram_id=None)
        response = await client.post(
            url="/api/register",
            json=data.model_dump(),
        )
        assert response.status_code == 201
        
        user_dao = UserDao(session=db_session)
        user = await user_dao.get_user_by_field(field=UserFields.USERNAME, value=username)
        assert user is not None
        return user
    
    return _create_user


@pytest.fixture
def jwt_bearer_mock_fabric():
    def _jwt_bearer_mock(user_id: int):
        token_data = JWTDecodedData(
            sub=str(user_id),
            sid=123,
            exp=123,
            type=SessionType.BEARER,
        )

        def mock_verify_user():
            return token_data

        app.dependency_overrides[verify_user] = mock_verify_user

        return token_data

    yield _jwt_bearer_mock

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def bearer_token_fabric(client: AsyncClient):
    async def _get_bearer_token(username: str, password: str = T.TEST_USER_PASSWORD):
        data = LoginRequest(username=username, password=password)
        response = await client.post(
            url="/api/login",
            json=data.model_dump(),
        )
        assert response.status_code == 200

        response_data = response.json()
        bearer_token = response_data["data"]['bearer_token']["token"]
        assert bearer_token is not None
        return bearer_token

    return _get_bearer_token

@pytest_asyncio.fixture
async def bearer_header_fabric(client: AsyncClient):
    async def _get_bearer_header(username: str, password: str = T.TEST_USER_PASSWORD):
        data = LoginRequest(username=username, password=password)
        response = await client.post(
            url="/api/login",
            json=data.model_dump(),
        )
        assert response.status_code == 200

        response_data = response.json()
        bearer_token = response_data['data']["bearer_token"]["token"]
        assert bearer_token is not None
        return {"Authorization": f"Bearer {bearer_token}"}

    return _get_bearer_header

@pytest_asyncio.fixture
async def refresh_token_fabric(client: AsyncClient):
    async def _get_refresh_token(username: str, password: str = T.TEST_USER_PASSWORD):
        data = LoginRequest(username=username, password=password)
        response = await client.post(
            url="/api/login",
            json=data.model_dump(),
        )
        assert response.status_code == 200

        response_data = response.json()
        refresh_token = response_data['data']["refresh_token"]["token"]
        assert refresh_token is not None
        return refresh_token

    return _get_refresh_token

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
        type=SessionType.BEARER,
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
        type=SessionType.REFRESH,
    )

    def mock_verify_user():
        return token_data

    app.dependency_overrides[verify_refresh_token] = mock_verify_user

    yield token_data

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def test_user(
    client: AsyncClient,
    db_session: AsyncSession,
) -> Users:
    data = RegisterRequestData(
        username=T.TEST_USERNAME,
        password=T.TEST_USER_PASSWORD,
        telegram_id=T.TEST_TELEGRAM_ID,
    )

    response = await client.post(url="/api/register", json=data.model_dump())
    assert response.status_code == 201

    dao = UserDao(session=db_session)
    user = await dao.get_user_by_field(field=UserFields.USERNAME, value=T.TEST_USERNAME)
    assert user is not None
    assert user.username == T.TEST_USERNAME
    assert user.telegram_id == T.TEST_TELEGRAM_ID
    assert verify_password(password=T.TEST_USER_PASSWORD, password_hash=user.password_hash)
    return user

