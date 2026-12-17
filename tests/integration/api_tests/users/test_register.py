import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.dao.userDao import UserDao, UserFields
from backend.schemas.server_requests import RegisterRequestData
from backend.services.secrets import verify_password
from backend.core.settings import get_test_variables


T = get_test_variables()  # Test Variables


@pytest.mark.asyncio
async def test_register__ok(
    client: AsyncClient,
    db_session: AsyncSession,
):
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


@pytest.mark.asyncio
async def test_register__duplicate__returns_conflict(
    client: AsyncClient,
    db_session: AsyncSession,
):
    data = RegisterRequestData(
        username=T.TEST_USERNAME,
        password=T.TEST_USER_PASSWORD,
        telegram_id=T.TEST_TELEGRAM_ID,
    )
    response = await client.post(url="/api/register", json=data.model_dump())
    assert response.status_code == 201

    data.password = "another_password"
    data.telegram_id = 10000000000

    response = await client.post(url="/api/register", json=data.model_dump())
    assert response.status_code == 409

    dao = UserDao(session=db_session)
    user = await dao.get_user_by_field(field=UserFields.USERNAME, value=T.TEST_USERNAME)
    assert user is not None
    assert user.username == T.TEST_USERNAME
    assert user.telegram_id == T.TEST_TELEGRAM_ID
    assert verify_password(password=T.TEST_USER_PASSWORD, password_hash=user.password_hash)


@pytest.mark.asyncio
async def test_register__without_telegram_id__201(
    client: AsyncClient,
):
    data = RegisterRequestData(
        username=T.TEST_USERNAME,
        password=T.TEST_USER_PASSWORD,
    )

    response = await client.post(url="/api/register", json=data.model_dump())
    assert response.status_code == 201


@pytest.mark.parametrize(
    "id, username, password, telegram_id, expected_code",
    [
        ("Short Username", "Max", "password", 1910592094, 422),
        ("Long username", "MaxMaxMaxMaxMaxMaxMaxMaxMaxMaxMaxMaxMaxMaxMaxMax", "password", 1910592094, 422),
        ("Username with space", "Max and Mia", "password", 1910592094, 422),
        ("Ok Username", "Maxim", "password", 1910592094, 201),
        ("Short passwrod", "Maxim", "pas", 1910592094, 422),
        ("Long passwrod", "Maxim", "passwordpasswordpasswordpasswordpasswordpassword", 1910592094, 422),
        ("Password with space", "Maxim", "password and pas", 1910592094, 422),
        ("Ok passwrod", "Maxim", "pass", 1910592094, 201),
        ("Short telegram id", "Maxim", "pass", 1000, 422),
        ("Long telegram id", "Maxim", "pass", 19105920940192383829238, 422),
        ("Ok telegram id", "Maxim", "pass", 1910592094, 201),
    ],
)
async def test_register_validation__various_fields(
    id: str,
    username: str,
    password: str,
    telegram_id: int,
    expected_code: int,
    client: AsyncClient,
    db_session: AsyncSession,
):
    data = {
        "username": username,
        "password": password,
        "telegram_id": telegram_id
    }
    response = await client.post(
        url="/api/register",
        json=data,
    )

    assert response.status_code == expected_code
    if expected_code == 201:
        dao = UserDao(session=db_session)
        user = await dao.get_user_by_field(field=UserFields.USERNAME, value=username)
        assert user is not None
        assert user.username == username
        assert user.telegram_id == telegram_id
        assert verify_password(password=password, password_hash=user.password_hash)
