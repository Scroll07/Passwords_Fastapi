import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.settings import get_test_variables
from backend.dao.userDao import Users
from backend.dao.session_dao import SessionDao
from backend.schemas.server_requests import LoginRequest
from backend.services.jwt_service import JWT_Service

T = get_test_variables() # Test Variables

@pytest.mark.asyncio
async def test_login__ok(
    client: AsyncClient,
    test_user: Users,
    db_session: AsyncSession,
    jwt_service: JWT_Service
    ):
    data = LoginRequest(
        username=test_user.username, password=T.TEST_USER_PASSWORD
        )

    response = await client.post(url="/api/login", json=data.model_dump())
    assert response.status_code == 200
    # verify tokens
    response_data = response.json()
    bearer_token = response_data['data']['bearer_token']['token']
    refresh_token = response_data['data']['refresh_token']['token']    
    decoded_bearer = jwt_service.verify_token(token=bearer_token)    
    decoded_refresh = jwt_service.verify_token(token=refresh_token)    
    
    session_dao = SessionDao(session=db_session)
    bearer_session = await session_dao.get_session(session_id=decoded_bearer.sid)
    assert bearer_session is not None
    refresh_session = await session_dao.get_session(session_id=decoded_refresh.sid)
    assert refresh_session is not None
    assert bearer_session.user_id == refresh_session.user_id == test_user.id == int(decoded_bearer.sub) == int(decoded_refresh.sub)
    


@pytest.mark.asyncio
async def test_login__wrong_creds__returns_unauthorized(
    client: AsyncClient,
    test_user: Users
    ):
    login_data = LoginRequest(
        username=test_user.username,
        password="wrong_password"
    )

    response = await client.post(url="/api/login", json=login_data.model_dump())

    assert response.status_code == 401
