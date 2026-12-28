from enum import StrEnum

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Sequence

from backend.models.model import Vaults, Users
from backend.schemas.vaults import EncryptedUserVault


class VaultFields(StrEnum):
    ID = 'id'
    NAME = 'name'

# Auto Commit at the end of every method
class VaultDao:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        
    async def create_vault(
        self,
        user_id: int,
        name: str,
        encrypted_passwords: str,
        salt: str,
        encrypted_dek: bytes
    ) -> Vaults:
        new_vault = Vaults(
            user_id=user_id,
            name=name,
            encrypted_passwords=encrypted_passwords,
            salt=salt,
            encrypted_dek=encrypted_dek      
        )
        
        self.session.add(new_vault)
        await self.session.flush()
        await self.session.commit()
        return new_vault
    
    async def get_vault_by_field(self, field: VaultFields, value: str | int, user_id: int) -> Vaults | None:
        column = getattr(Vaults, field)
        query = select(Vaults).where(Vaults.user_id == user_id, column == value)
        result = await self.session.execute(query)
        vault = result.scalar_one_or_none()
        return vault
    
    async def delete_vault(self, user_id: int, vault_id: int) -> Vaults | None:
        vault_to_delete = await self.get_vault_by_field(field=VaultFields.ID, value=vault_id, user_id=user_id)
        if vault_to_delete is None:
                return None
        await self.session.delete(vault_to_delete)
        await self.session.commit()
        return vault_to_delete
    
    # no commit
    async def increment_vault_version(self, user_id: int, vault_id: int) -> Vaults | None:
        vault_to_increment = await self.get_vault_by_field(field=VaultFields.ID, value=vault_id, user_id=user_id)
        if vault_to_increment is None:
            return None
        vault_to_increment.version += 1
        return vault_to_increment
    
    async def get_user_vaults(self, user_id: int) -> Sequence[Vaults]:
        query = select(Vaults).where(Vaults.user_id == user_id)
        result = await self.session.execute(query)
        vaults = result.scalars().all()
        return vaults
    
    async def get_encrypted_vault_data(self, user_id: int, vault_id: int) -> EncryptedUserVault | None:
        query = (
            select(Vaults.id, Vaults.name, Vaults.salt, Vaults.encrypted_dek, Vaults.encrypted_passwords, Vaults.version)
                .where(Vaults.user_id == user_id, Vaults.id == vault_id)
            )
        result = await self.session.execute(query)
        data = result.one_or_none()
        if data is not None:
            return EncryptedUserVault.model_validate(data)
        return None
        