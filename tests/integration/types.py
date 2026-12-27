from typing import Protocol
from httpx import AsyncClient

from backend.models.model import Users, Vaults


class UserFabricProtocol(Protocol):
    async def __call__(self, username: str, password: str = ...) -> Users:
        ...
        
class VaultFabricProtocol(Protocol):
    async def __call__(self, vault_name: str, username: str, password: str = ...) -> Vaults:
        ...
        
class BearerTokenFabricProtocol(Protocol):
    async def __call__(self, username: str, password: str = ...) -> str:
        ...

class RefreshTokenFabricProtocol(Protocol):
    async def __call__(self, username: str, password: str = ...) -> str:
        ...

class BearerHeaderFabricProtocol(Protocol):
    async def __call__(self, username: str, password: str = ...) -> dict[str, str]:
        ...

class VaultHeaderFabricProtocol(Protocol):
    async def __call__(self, username: str, vault_id: int, password: str = ...) -> dict[str, str]:
        ...

class VaultTokenFabricProtocol(Protocol):
    async def __call__(self, username: str, vault_id: int, password: str = ...) -> str:
        ...

class VaultBearerHeadersFabricProtocol(Protocol):
    async def __call__(self, username: str, vault_id: int, password: str = ...) -> dict[str, str]:
        ...
        
class ExpiredVaultTokenFabricProtocol(Protocol):
    async def __call__(self, username: str, vault_id: int) -> str:
        ...
        
class SetBearerCookieProtocol(Protocol):
    async def __call__(self, u_client: AsyncClient, username: str = ..., password: str = ...) -> AsyncClient:
        ...
        
class SetVaultCookieProtocol(Protocol):
    async def __call__(self, u_client: AsyncClient, vault_id: int, username: str = ..., password: str = ...) -> AsyncClient:
        ...
       
class PasswordFactoryProtocol(Protocol):
    async def __call__(
        self,
        p_service: str,
        p_username: str,
        p_password: str,
        p_note: str,
        p_gen: bool,
        username: str = ..., 
        password: str = ...,
        vault_name: str = ...
    ) -> Vaults:
        ...