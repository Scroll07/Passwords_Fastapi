import pytest
from httpx import AsyncClient

from backend.core.settings import get_test_variables
from backend.schemas.server_requests import LoginRequest, WebChangePasswordSchema
from tests.integration.types import (
    UserFabricProtocol,
    BearerTokenFabricProtocol
)

T = get_test_variables() # Test Variables

@pytest.mark.asyncio
async def test_change_password__ok(
    client: AsyncClient,
    user_factory: UserFabricProtocol,
    bearer_token_fabric: BearerTokenFabricProtocol,
    ):
    username = T.TEST_USERNAME
    await user_factory(username=username)
    bearer_token = await bearer_token_fabric(username=username)
    new_password = "New_password"
    data = WebChangePasswordSchema(
        current_password=T.TEST_USER_PASSWORD,
        new_password=new_password,
        username=username
    ).model_dump()
    
    client.cookies.set("bearer_token", bearer_token)
    response = await client.post(
        url='/web/change-password',
        # cookies={'bearer_token': bearer_token},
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
    

    
    