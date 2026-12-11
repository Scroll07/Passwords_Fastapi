import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from http.cookies import SimpleCookie
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

from backend.schemas.api import LoginRequest
from backend.core.settings import get_test_variables
from backend.dao.userDao import Users, UserDao, UserFields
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
    client.cookies.set('refresh_token', refresh_token)
    response = await client.post(url="/web/refresh")
    assert response.status_code == 200
    # check cookies
    set_cookie_headers = response.headers.get_list("set-cookie")
    assert len(set_cookie_headers) > 0
    cookie = SimpleCookie()
    for header in set_cookie_headers:
        cookie.load(header)
    
    now = datetime.now(timezone.utc)
    
    bearer_cookie = cookie['bearer_token']
    assert len(bearer_cookie.value) > 0
    assert bearer_cookie['httponly'] is True
    assert bearer_cookie['path'] == '/'
    assert bearer_cookie['samesite'] == 'lax'
    assert parsedate_to_datetime(bearer_cookie['expires']) > now
    
    refresh_cookie = cookie['refresh_token']
    assert len(refresh_cookie.value) > 0
    assert refresh_cookie['httponly'] is True
    assert refresh_cookie['path'] == '/'
    assert refresh_cookie['samesite'] == 'lax'
    assert parsedate_to_datetime(refresh_cookie['expires']) > now
    
    # verify tokens
    bearer_token = bearer_cookie.value
    refresh_token = refresh_cookie.value
    decoded_bearer = jwt_service.verify_token(token=bearer_token)    
    decoded_refresh = jwt_service.verify_token(token=refresh_token)    
    
    user_dao = UserDao(session=db_session)
    user = await user_dao.get_user_by_field(field=UserFields.USERNAME, value=T.TEST_USERNAME)
    assert user is not None
    
    session_dao = SessionDao(session=db_session)
    bearer_session = await session_dao.get_session(session_id=decoded_bearer.sid)
    assert bearer_session is not None
    refresh_session = await session_dao.get_session(session_id=decoded_refresh.sid)
    assert refresh_session is not None
    assert bearer_session.user_id == refresh_session.user_id == user.id == int(decoded_bearer.sub) == int(decoded_refresh.sub)
    