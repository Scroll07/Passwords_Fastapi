import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.schemas.api import LoginRequest
from backend.core.settings import get_test_variables
from backend.dao.userDao import Users
from backend.dao.session_dao import SessionDao
from backend.services.jwt_service import JWT_Service
from tests.integration.types import RefreshTokenFabricProtocol

T = get_test_variables() # Test Variables

@pytest.mark.asyncio
async def test_refresh__ok(
    client: AsyncClient,
    test_user: Users,
    db_session: AsyncSession,
    jwt_service: JWT_Service,
    refresh_token_fabric: RefreshTokenFabricProtocol
    ):
    refresh_token = await refresh_token_fabric(username=T.TEST_USERNAME)
    header = {'Refresh': refresh_token}
    response = await client.post(url="/api/refresh", headers=header)
    assert response.status_code == 200
    # verify tokens
    response_data = response.json()
    bearer_token = response_data['bearer_token']['token']
    refresh_token = response_data['refresh_token']['token']    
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
    response = await client.post(url="/api/refresh")

    assert response.status_code == 401
