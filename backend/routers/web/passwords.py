from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api_dependencies import RequstVaultDependecie
from backend.core.logger import get_logger
from backend.dependencies import get_db
from backend.password_manager.core.password_tool import PasswordTool
from backend.password_manager.schemas.passwords import Password
from backend.schemas.jwt import JWTDecodedData
from backend.schemas.server_requests import PasswordDataRequest
from backend.schemas.server_responses import ApiResponse
from backend.web_dependencies import verify_vault_session, verify_web_user

logger = get_logger(__name__)

web_passwords = APIRouter()


@web_passwords.post(
    "/vaults/{vault_id}/passwords/add",
    status_code=201,
    response_model=ApiResponse[None],
)
async def add__router(
    vault_id: int,
    payload: PasswordDataRequest,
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
            session=db,
        )
        pas_data = payload.pas_data
        await password_tool.add_command(
            service=pas_data.service,
            username=pas_data.username,
            password=pas_data.password,
            note=pas_data.note,
            gen=payload.gen
        )

        vault_data.vault.entries += 1
        vault_data.vault.version += 1
        await db.commit()

        logger.info("Password entry created; user_id=%s vault_id=%s", user_id, vault_id)
        return ApiResponse(
            ok=True,
            detail="Password entry created successfully",
        )
    except ValidationError as e:
        logger.warning("Password entry creation validation error; user_id=%s; vault_id=%s", user_id, vault_id)
        raise HTTPException(422, detail=e.errors()[0]["msg"])
    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "Unexpected error while adding password; user_id=%s vault_id=%s",
            user_id,
            vault_id,
        )
        raise HTTPException(500, detail="Internal server error")


@web_passwords.post(
    "/vaults/{vault_id}/passwords/get",
    response_model=ApiResponse[list[Password] | Password],
)
async def get__router(
    vault_id: int,
    service: str = Body(default=""),
    get_all: bool = Body(default=False),
    strict: bool = Body(default=False),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info(
        "Get passwords attempt; user_id=%s vault_id=%s get_all=%s",
        user_id,
        vault_id,
        get_all,
    )

    try:
        password_tool = PasswordTool(
            user_id=user_id,
            vault=vault_data.vault,
            dek=vault_data.dek,
            session=db,
        )

        service = service.strip()
        if len(service) < 1 and not get_all:
            raise HTTPException(
                422, detail="Either 'service' or 'get_all=True' must be provided"
            )

        passwords = await password_tool.get_command(
            service=service, get_all=get_all, strict=strict
        )

        logger.info("Passwords fetched; user_id=%s vault_id=%s", user_id, vault_id)
        return ApiResponse(
            ok=True,
            detail="Passwords retrieved successfully",
            data=passwords,
        )
    except ValueError as e:
        logger.warning(
            "ValueError while getting passwords; user_id=%s vault_id=%s error=%s",
            user_id,
            vault_id,
            e,
        )
        raise HTTPException(400, detail=str(e))
    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "Unexpected error while getting passwords; user_id=%s vault_id=%s",
            user_id,
            vault_id,
        )
        raise HTTPException(500, detail="Internal server error")


@web_passwords.post(
    "/vaults/{vault_id}/passwords/delete",
    response_model=ApiResponse[None],
)
async def delete__router(
    vault_id: int,
    service: str = Body(min_length=1),
    delete_all: bool = Body(False),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info(
        "Delete password attempt; user_id=%s vault_id=%s delete_all=%s",
        user_id,
        vault_id,
        delete_all,
    )

    try:
        password_tool = PasswordTool(
            user_id=user_id,
            vault=vault_data.vault,
            dek=vault_data.dek,
            session=db,
        )

        await password_tool.delete_command(service=service, delete_all=delete_all)

        vault_data.vault.version += 1
        if delete_all:
            vault_data.vault.entries = 0
        else:
            vault_data.vault.entries = max(0, vault_data.vault.entries - 1)
        await db.commit()

        logger.info("Password deleted; user_id=%s vault_id=%s", user_id, vault_id)
        return ApiResponse(
            ok=True,
            detail="Password entry deleted successfully",
        )
    except ValueError as e:
        logger.warning(
            "ValueError while deleting password; user_id=%s vault_id=%s error=%s",
            user_id,
            vault_id,
            e,
        )
        raise HTTPException(400, detail=str(e))
    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "Unexpected error while deleting password; user_id=%s vault_id=%s",
            user_id,
            vault_id,
        )
        raise HTTPException(500, detail="Internal server error")


@web_passwords.post(
    "/vaults/{vault_id}/passwords/update",
    response_model=ApiResponse[None],
)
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
            session=db,
        )

        await password_tool.edit_command(
            service=password_data.service,
            username=password_data.username,
            password=password_data.password,
            note=password_data.note,
        )

        vault_data.vault.version += 1
        await db.commit()

        logger.info("Password updated; user_id=%s vault_id=%s", user_id, vault_id)
        return ApiResponse(
            ok=True,
            detail="Password entry updated successfully",
        )
    except ValueError as e:
        logger.warning(
            "ValueError while updating password; user_id=%s vault_id=%s error=%s",
            user_id,
            vault_id,
            e,
        )
        raise HTTPException(400, detail=str(e))
    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "Unexpected error while updating password; user_id=%s vault_id=%s",
            user_id,
            vault_id,
        )
        raise HTTPException(500, detail="Internal server error")
