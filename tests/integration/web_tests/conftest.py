import pytest_asyncio
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.settings import get_test_variables
from backend.schemas.server_requests import LoginRequest
from tests.integration.types import SetBearerCookieProtocol


T = get_test_variables() # Test Variables

@pytest_asyncio.fixture
async def set_bearer_cookie():
    async def _set_bearer_cookie_to_client(
        u_client: AsyncClient, 
        username: str = T.TEST_USERNAME, 
        password: str = T.TEST_USER_PASSWORD
        ):
        data = LoginRequest(username=username, password=password)
        old_refresh_token = u_client.cookies.get('refresh_token')
        old_vault_token = u_client.cookies.get('vault_token')
        u_client.cookies.clear()
        response = await u_client.post(
            url="/web/login",
            json=data.model_dump()
        )
        assert response.status_code == 200
        bearer_token = response.cookies.get('bearer_token')
        assert bearer_token is not None
        
        u_client.cookies.clear()
        u_client.cookies.set('bearer_token', bearer_token)
        if old_refresh_token:
            u_client.cookies.set('refresh_token', old_refresh_token)
        if old_vault_token:
            u_client.cookies.set('vault_token', old_vault_token)
        return u_client
        
    return _set_bearer_cookie_to_client

@pytest_asyncio.fixture
async def set_vault_cookie(
    set_bearer_cookie: SetBearerCookieProtocol
    ):
    async def _set_vault_cookie_to_client(
        u_client: AsyncClient, 
        vault_id: int, 
        username: str = T.TEST_USERNAME, 
        password: str = T.TEST_USER_PASSWORD
        ):
        old_bearer_token = u_client.cookies.get('bearer_token')
        old_refresh_token = u_client.cookies.get('refresh_token')
        u_client.cookies.clear()
        
        await set_bearer_cookie(u_client=u_client, username=username, password=password)
        response = await u_client.post(
            url=f"/web/vaults/{vault_id}/unlock",
            json=T.TEST_VAULT_PASSWORD
        )
        assert response.status_code == 200
        vault_token = response.cookies.get('vault_token')
        assert vault_token is not None
        
        u_client.cookies.clear()
        u_client.cookies.set('vault_token', vault_token)
        if old_bearer_token is not None:
            u_client.cookies.set('bearer_token', old_bearer_token)
        if old_refresh_token is not None:
            u_client.cookies.set('refresh_token', old_refresh_token)
        return u_client
    return _set_vault_cookie_to_client


    

            