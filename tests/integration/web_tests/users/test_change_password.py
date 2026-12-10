import pytest
from httpx import AsyncClient

from backend.schemas.api import WebChangePasswordSchema, LoginRequest
from backend.core.settings import get_test_variables
from tests.integration.types import (
    UserFabricProtocol,
    BearerHeaderFabricProtocol
)

T = get_test_variables() # Test Variables

@pytest.mark.asyncio
async def test_change_password__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    bearer_header_fabric: BearerHeaderFabricProtocol,
    ):
    username = T.TEST_USERNAME
    await user_factory(username=username)
    header = await bearer_header_fabric(username=username)
    new_password = "New_password"
    data = WebChangePasswordSchema(
        current_password=T.TEST_USER_PASSWORD,
        new_password=new_password,
        username=username
    ).model_dump()
    
    response = await client.post(
        url='/web/change-password',
        headers=header,
        json=data
    )
    assert response.status_code == 200
    
    data = LoginRequest(
        username=T.TEST_USERNAME,
        password=new_password
    ).model_dump()
    
    response = await client.post(
        url='/api/login',
        json=data
    )
    assert response.status_code == 200
    

    
    