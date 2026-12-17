from pydantic import BaseModel
from typing import TypeVar, Generic

from backend.schemas.jwt import EncodedToken
from backend.schemas.statuses import PullStatuses, PushStatuses
from backend.schemas.vaults import EncryptedUserVault, VaultData


T = TypeVar('T')

class ApiResponse(BaseModel, Generic[T]):
    ok: bool
    detail: str
    data: T | None = None


class TokenPairData(BaseModel):
    bearer_token: EncodedToken
    refresh_token: EncodedToken

class CreateVaultResponse(BaseModel):
    vault_id: int

class UnlockVaultData(BaseModel):
    vault_token: EncodedToken

class PushData(BaseModel):
    vault_id: int
    status: PushStatuses
    
class PullData(BaseModel):
    vault_data: EncryptedUserVault | None = None
    status: PullStatuses
    
class DeleteVaultResponse(BaseModel):
    vault_id: int
    vault_name: str
    
class RenameVaultResponse(BaseModel):
    vault_id: int
    old_vault_name: str
    new_vault_name: str
    
