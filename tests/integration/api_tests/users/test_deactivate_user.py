import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.schemas.api import LoginRequest
from backend.core.settings import get_test_variables
from backend.dao.userDao import Users, UserDao, UserFields
from backend.dao.session_dao import SessionDao
from backend.services.jwt_service import JWT_Service
from tests.integration.types import BearerHeaderFabricProtocol, RefreshTokenFabricProtocol

T = get_test_variables() # Test Variables

@pytest.mark.asyncio
async def test_deactivate_user__ok(
    client: AsyncClient,
    test_user: Users,
    db_session: AsyncSession,
    bearer_header_fabric: BearerHeaderFabricProtocol
    ):
    header = await bearer_header_fabric(username=T.TEST_USERNAME)
    response = await client.post(url="/api/users/me/deactivate", headers=header)
    assert response.status_code == 200
    
    user_dao = UserDao(session=db_session)
    user = await user_dao.get_user_by_field(field=UserFields.ID, value=test_user.id)
    assert user is not None
    assert user.is_active == False
    

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url", [
        '/api/refresh',
        '/api/logout',
        '/api/change-password',
        '/api/users/me/deactivate',
        '/api/users/me/delete'
    ]
)
async def test_deactivate_user__parametrize(
    url: str,
    client: AsyncClient,
    test_user: Users,
    db_session: AsyncSession,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    refresh_token_fabric: RefreshTokenFabricProtocol
    ):
    header = await bearer_header_fabric(username=T.TEST_USERNAME)
    response = await client.post(url="/api/users/me/deactivate", headers=header)
    assert response.status_code == 200

    if url == "/api/refresh":
        refresh_token = await refresh_token_fabric(username=T.TEST_USERNAME)
        header = {'Refresh': refresh_token}
    response = await client.post(url=url, headers=header)
    assert response.status_code == 401
    assert response.json()['detail'] == 'This account is not active'
    

