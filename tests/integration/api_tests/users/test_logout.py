import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.settings import get_test_variables
from backend.services.jwt_service import JWT_Service
from backend.dao.userDao import Users, UserDao, UserFields
from backend.dao.session_dao import SessionDao
from tests.integration.types import UserFabricProtocol, BearerTokenFabricProtocol

T = get_test_variables() # Test Variables


@pytest.mark.asyncio
async def test_logout__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    bearer_token_fabric: BearerTokenFabricProtocol,
    db_session: AsyncSession,
    jwt_service: JWT_Service
    ):
    username = T.TEST_USERNAME
    await user_factory(username=username)
    bearer_token = await bearer_token_fabric(username=username)
    
    response = await client.post(
        url='/api/logout',
        headers={"Authorization": f'Bearer {bearer_token}'}
    )
    assert response.status_code == 200
    
    token_data = jwt_service.verify_token(token=bearer_token)
    
    user_dao = UserDao(session=db_session)
    user = await user_dao.get_user_by_field(field=UserFields.USERNAME, value=username)
    assert user is not None
    
    session_dao = SessionDao(session=db_session)
    session = await session_dao.get_session(session_id=token_data.sid)
    assert session is not None
    assert session.user_id == user.id == int(token_data.sub)
    assert session.is_active == False

    
    
    