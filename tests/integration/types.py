from typing import Protocol

from backend.schemas.jwt import JWTDecodedData

class UserFabricProtocol(Protocol):
    async def __call__(self, username: str, password: str = ...) -> None:
        ...
        
class VaultFabricProtocol(Protocol):
    async def __call__(self, vault_name: str, username: str, password: str = ...) -> int:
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

class VaultBearerHeadersFabricProtocol(Protocol):
    async def __call__(self, username: str, vault_id: int, password: str = ...) -> dict[str, str]:
        ...
        
class ExpiredVaultTokenFabricProtocol(Protocol):
    async def __call__(self, username: str, vault_id: int) -> str:
        ...