from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api_dependencies import RequstVaultDependecie
from backend.schemas.jwt import JWTDecodedData
from backend.dependencies import get_db
from backend.web_dependencies import verify_vault_session, verify_web_user
from backend.core.logger import get_logger
from backend.password_manager.schemas.passwords import PasswordDataRequest, Password
from backend.password_manager.core.password_tool import PasswordTool

logger = get_logger(__name__)

web_passwords = APIRouter()


@web_passwords.post('/vaults/{vault_id}/passwords/add')
async def add__router(
    vault_id: int,
    password_data: PasswordDataRequest,
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info("Add password attempt; user_id=%s vault_id=%s", user_id, vault_id)

    try:
        password_tool = PasswordTool(
            user_id=user_id,
            vault=vault_data.vault,
            dek=vault_data.dek,
            session=db
        )
        pas_data = password_data.pas_data
        await password_tool.add_command(
            service=pas_data.service,
            username=pas_data.username,
            password=pas_data.password,
            note=pas_data.note
        )
        
        # Vault changes
        vault_data.vault.entries += 1
        vault_data.vault.version += 1
        await db.commit()

        logger.info("Password entry created; user_id=%s vault_id=%s", user_id, vault_id)
        return {
            "ok": True,
            "detail": "New password entry was created"
        }
    except ValueError as e:
        logger.warning("ValueError while adding password; user_id=%s vault_id=%s error=%s", user_id, vault_id, e)
        raise HTTPException(400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected error while adding password; user_id=%s vault_id=%s", user_id, vault_id)
        raise HTTPException(500, detail="Internal server error")


@web_passwords.post('/vaults/{vault_id}/passwords/get')
async def get__router(
    vault_id: int,
    service: str = Body(default=''),
    get_all: bool = Body(default=False),
    strict: bool = Body(default=False),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info("Get passwords attempt; user_id=%s vault_id=%s get_all=%s", user_id, vault_id, get_all)

    try:
        password_tool = PasswordTool(
            user_id=user_id,
            vault=vault_data.vault,
            dek=vault_data.dek,
            session=db
        )

        service = service.strip()
        if len(service) < 1 and not get_all:
            raise HTTPException(400, detail="Request must include service name or get_all parameter")

        passwords = await password_tool.get_command(service=service, get_all=get_all, strict=strict)

        logger.info("Passwords fetched; user_id=%s vault_id=%s", user_id, vault_id)
        return {
            "ok": True,
            "passwords": passwords,  # list[Password] | Password (if strict=True)
        }
    except ValueError as e:
        logger.warning("ValueError while getting passwords; user_id=%s vault_id=%s error=%s", user_id, vault_id, e)
        raise HTTPException(400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected error while getting passwords; user_id=%s vault_id=%s", user_id, vault_id)
        raise HTTPException(500, detail="Internal server error")


@web_passwords.post('/vaults/{vault_id}/passwords/delete')
async def delete__router(
    vault_id: int,
    service: str = Body(min_length=1),
    delete_all: bool = Body(False),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info("Delete password attempt; user_id=%s vault_id=%s delete_all=%s", user_id, vault_id, delete_all)

    try:
        password_tool = PasswordTool(
            user_id=user_id,
            vault=vault_data.vault,
            dek=vault_data.dek,
            session=db
        )

        await password_tool.delete_command(service=service, delete_all=delete_all) # commiting in this method
        
        # Vault changes
        vault_data.vault.version += 1 
        vault_data.vault.entries -= 1
        await db.commit() # commit
        

        logger.info("Password deleted; user_id=%s vault_id=%s", user_id, vault_id)
        return {
            "ok": True,
            "detail": "Password was deleted"
        }
    except ValueError as e:
        logger.warning("ValueError while deleting password; user_id=%s vault_id=%s error=%s", user_id, vault_id, e)
        raise HTTPException(400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected error while deleting password; user_id=%s vault_id=%s", user_id, vault_id)
        raise HTTPException(500, detail="Internal server error")


@web_passwords.post('/vaults/{vault_id}/passwords/update')
async def update__router(
    password_data: Password,
    vault_id: int,
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info("Update password attempt; user_id=%s vault_id=%s", user_id, vault_id)

    try:
        password_tool = PasswordTool(
            user_id=user_id,
            vault=vault_data.vault,
            dek=vault_data.dek,
            session=db
        )

        await password_tool.edit_command(
            serivce=password_data.service,
            username=password_data.username,
            password=password_data.password,
            note=password_data.note
        )
        
        # Vault changes
        vault_data.vault.version += 1
        await db.commit()

        logger.info("Password updated; user_id=%s vault_id=%s", user_id, vault_id)
        return {
            "ok": True,
            "detail": "Password data was updated"
        }
    except ValueError as e:
        logger.warning("ValueError while updating password; user_id=%s vault_id=%s error=%s", user_id, vault_id, e)
        raise HTTPException(400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected error while updating password; user_id=%s vault_id=%s", user_id, vault_id)
        raise HTTPException(500, detail="Internal server error")
