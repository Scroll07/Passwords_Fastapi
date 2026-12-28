import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from http.cookies import SimpleCookie

from backend.core.settings import get_test_variables
from backend.dao.userDao import Users
from backend.dao.session_dao import SessionDao
from tests.integration.types import BearerTokenFabricProtocol

T = get_test_variables() # Test Variables


@pytest.mark.asyncio
async def test_logout__ok(
    client: AsyncClient,
    test_user: Users,
    bearer_token_fabric: BearerTokenFabricProtocol,
    db_session: AsyncSession,
    ):
    username = T.TEST_USERNAME
    bearer_token = await bearer_token_fabric(username=username)
    
    client.cookies.set("bearer_token", bearer_token)
    response = await client.post(
        url='/web/logout',
        # cookies={"bearer_token": bearer_token}
    )
    assert response.status_code == 303
    
    set_cookie_headers = response.headers.get_list("set-cookie")    
    assert len(set_cookie_headers) > 0
    cookie = SimpleCookie()
    for header in set_cookie_headers:
        cookie.load(header)
    bearer_cookie = cookie['bearer_token']
    refresh_cookie = cookie['refresh_token']
    vault_cookie = cookie['vault_token']
    assert bearer_cookie.value == refresh_cookie.value == vault_cookie.value == ""
    
    
    session_dao = SessionDao(session=db_session)
    sessions = await session_dao.get_active_user_sessions(user_id=test_user.id)
    assert len(sessions) == 0
    
    
    