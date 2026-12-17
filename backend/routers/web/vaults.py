import datetime
from urllib.parse import quote
from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api_dependencies import RequstVaultDependecie
from backend.core.logger import get_logger
from backend.dao.userDao import UserDao
from backend.dao.vaultDao import VaultDao, VaultFields, Vaults
from backend.dependencies import get_db
from backend.password_manager.core.crypto import (
    decrypt_dek,
    decrypt_vault_passwords,
    derive_key,
)
from backend.password_manager.services.password import create_user_vault
from backend.schemas.db_schema import SessionType
from backend.schemas.jwt import JWTDecodedData
from backend.schemas.server_responses import (
    ApiResponse,
    CreateVaultResponse,
    DeleteVaultResponse,
    RenameVaultResponse,
)
from backend.schemas.statuses import SortByVaults
from backend.schemas.vaults import VaultData
from backend.services.cookies import add_vault_cookie
from backend.services.jwt_service import (
    JWT_Service,
    create_token_and_session,
    get_jwt_service,
)
from backend.web_dependencies import (
    verify_vault_session,
    verify_web_user,
    web__check_vault_exists,
)

logger = get_logger(__name__)

web_vaults = APIRouter()


@web_vaults.post("/vaults/create", status_code=201, response_model=ApiResponse[CreateVaultResponse])
async def create_vault__router(
    vault_name: str = Body(..., max_length=32, min_length=1),
    vault_master_password: str = Body(..., max_length=32, min_length=4),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info("Create vault attempt; user_id=%s", user_id)

    try:
        dao = UserDao(session=db)
        user_data = await dao.get_user_data(user_id=user_id)
        if not user_data:
            logger.warning("User not found; user_id=%s", user_id)
            raise HTTPException(404, detail="User not found")

        vault_name = vault_name.strip()
        vault_dao = VaultDao(session=db)
        vault = await vault_dao.get_vault_by_field(
            field=VaultFields.NAME, value=vault_name, user_id=user_id
        )
        if vault:
            logger.warning("Vault name conflict; user_id=%s vault_name=%s", user_id, vault_name)
            raise HTTPException(409, detail="Vault with this name already exists")

        encrypted_data = create_user_vault(master_password=vault_master_password)

        created_vault = await vault_dao.create_vault(
            user_id=user_id,
            name=vault_name,
            encrypted_passwords=encrypted_data.encrypted_passwords,
            salt=encrypted_data.salt,
            encrypted_dek=encrypted_data.encrypted_dek,
        )

        logger.info("Vault created; user_id=%s vault_name=%s", user_id, vault_name)
        return ApiResponse(
            ok=True,
            detail="Vault created successfully",
            data=CreateVaultResponse(vault_id=created_vault.id),
        )

    except ValidationError as e:
        logger.warning("Vault creation validation error; user_id=%s", user_id)
        raise HTTPException(422, detail=e.errors()[0]["msg"])
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected error while creating vault; user_id=%s", user_id)
        raise HTTPException(500, detail="Internal server error")


@web_vaults.post("/vaults/{vault_id}/delete", response_model=ApiResponse[DeleteVaultResponse])
async def delete_vault__router(
    vault_id: int,
    token_data: JWTDecodedData = Depends(verify_web_user),
    vault: Vaults = Depends(web__check_vault_exists),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info("Delete vault attempt; user_id=%s vault_id=%s", user_id, vault_id)

    try:
        vault_dao = VaultDao(session=db)
        deleted_vault = await vault_dao.delete_vault(user_id=user_id, vault_id=vault_id)
        if not deleted_vault:
            logger.warning("Vault not found on delete; user_id=%s vault_id=%s", user_id, vault_id)
            raise HTTPException(404, detail="Vault not found")

        logger.info("Vault deleted; user_id=%s vault_id=%s", user_id, vault_id)
        return ApiResponse(
            ok=True,
            detail="Vault deleted successfully",
            data=DeleteVaultResponse(
                vault_id=vault.id,
                vault_name=vault.name,
            ),
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "Unexpected error while deleting vault; user_id=%s vault_id=%s",
            user_id,
            vault_id,
        )
        raise HTTPException(500, detail="Internal server error")


@web_vaults.post("/vaults/{vault_id}/rename", response_model=ApiResponse[RenameVaultResponse])
async def rename_vault__router(
    vault_id: int,
    new_name: str = Body(min_length=1),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    vault: Vaults = Depends(web__check_vault_exists),
    db: AsyncSession = Depends(get_db),
):
    logger.info("Rename vault attempt; vault_id=%s", vault_id)

    try:
        old_name = vault.name
        vault.name = new_name.strip()
        vault.version += 1
        await db.commit()

        logger.info("Vault renamed; vault_id=%s", vault_id)

        return ApiResponse(
            ok=True,
            detail="Vault renamed successfully",
            data=RenameVaultResponse(
                vault_id=vault.id,
                old_vault_name=old_name,
                new_vault_name=vault.name,
            ),
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected error while renaming vault; vault_id=%s", vault_id)
        raise HTTPException(500, detail="Internal server error")


@web_vaults.get("/vaults", response_model=ApiResponse[list[VaultData]])
async def get_user_vaults__router(
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
    sort_by: SortByVaults = Query(SortByVaults.CREATED_AT),
):
    user_id = int(token_data.sub)
    logger.info("Get user vaults; user_id=%s sort_by=%s", user_id, sort_by.value)

    try:
        dao = VaultDao(session=db)
        vaults = await dao.get_user_vaults(user_id=user_id)

        vaults_data = [
            VaultData(
                id=v.id,
                name=v.name,
                entries=v.entries,
                pinned=v.pinned,
                version=v.version,
                created_at=v.created_at,
                updated_at=v.updated_at,
            )
            for v in vaults
        ]

        vaults_data.sort(key=lambda b: getattr(b, sort_by))

        logger.info("Vaults fetched; user_id=%s count=%s", user_id, len(vaults_data))
        return ApiResponse(
            ok=True,
            detail="Vaults retrieved successfully",
            data=vaults_data,
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected error while fetching user vaults; user_id=%s", user_id)
        raise HTTPException(500, detail="Internal server error")

@web_vaults.post("/vaults/{vault_id}/unlock", response_model=ApiResponse[None])
async def unlock_vault__router(
    vault_id: int,
    response: Response,
    vault_master_password: str = Body(..., min_length=4),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
    jwt_service: JWT_Service = Depends(get_jwt_service),
):
    user_id = int(token_data.sub)
    logger.info("Vault unlock attempt; user_id=%s vault_id=%s", user_id, vault_id)

    try:
        vault_dao = VaultDao(session=db)
        vault = await vault_dao.get_vault_by_field(
            field=VaultFields.ID, value=int(vault_id), user_id=user_id
        )
        if not vault:
            logger.warning("Vault not found on unlock; user_id=%s vault_id=%s", user_id, vault_id)
            raise HTTPException(404, detail="Vault not found")

        try:
            kek = derive_key(master_password=vault_master_password, salt_b64=vault.salt)
            dek = decrypt_dek(kek=kek, encrypted_dek=vault.encrypted_dek)
            decrypt_vault_passwords(encrypted_passwords=vault.encrypted_passwords, key=dek)
        except InvalidToken:
            logger.warning(
                "Invalid master password on unlock; user_id=%s vault_id=%s",
                user_id,
                vault_id,
            )
            raise HTTPException(401, detail="Invalid master password")

        vault_token = await create_token_and_session(
            session=db,
            jwt_service=jwt_service,
            user_id=user_id,
            token_type=SessionType.VAULT,
            vault_id=vault.id,
            dek=dek,
        )

        add_vault_cookie(response=response, jwt_service=jwt_service, value=vault_token.token)
        await db.commit()

        logger.info("Vault unlocked; user_id=%s vault_id=%s", user_id, vault_id)
        return ApiResponse(
            ok=True,
            detail="Vault unlocked successfully",
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "Unexpected error while unlocking vault; user_id=%s vault_id=%s",
            user_id,
            vault_id,
        )
        raise HTTPException(500, detail="Internal server error")


@web_vaults.post("/vaults/{vault_id}/status", response_model=ApiResponse[None])
async def status_vault__router(
    vault_id: int,
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_web_user),
):
    logger.info("Vault status active; vault_id=%s", vault_id)
    return ApiResponse(
        ok=True,
        detail="Vault session is active",
    )


@web_vaults.get("/vaults/{vault_id}/info", response_model=ApiResponse[VaultData])
async def get_vault__router(
    vault_id: int,
    vault: Vaults = Depends(web__check_vault_exists),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info("Get vault info; user_id=%s vault_id=%s", user_id, vault_id)

    try:
        vault_response_data = VaultData.model_validate(vault)
        logger.info("Vault info fetched; user_id=%s vault_id=%s", user_id, vault_id)
        return ApiResponse(
            ok=True,
            detail="Vault retrieved successfully",
            data=vault_response_data,
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "Unexpected error while fetching vault info; user_id=%s vault_id=%s",
            user_id,
            vault_id,
        )
        raise HTTPException(500, detail="Internal server error")


@web_vaults.post("/vaults/{vault_id}/change-pin", response_model=ApiResponse[None])
async def change_pin__router(
    vault_id: int,
    vault: Vaults = Depends(web__check_vault_exists),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info("Change vault pin; user_id=%s vault_id=%s", user_id, vault_id)

    try:
        vault.pinned = not vault.pinned
        await db.commit()

        action = "pinned" if vault.pinned else "unpinned"
        logger.info(
            "Vault pin changed; user_id=%s vault_id=%s pinned=%s",
            user_id,
            vault_id,
            vault.pinned,
        )

        return ApiResponse(
            ok=True,
            detail=f"Vault {action} successfully",
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "Unexpected error while changing vault pin; user_id=%s vault_id=%s",
            user_id,
            vault_id,
        )
        raise HTTPException(500, detail="Internal server error")


@web_vaults.post("/vaults/{vault_id}/download")
async def download_vault__router(
    vault_id: int,
    vault: Vaults = Depends(web__check_vault_exists),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    logger.info("Download vault; user_id=%s vault_id=%s", user_id, vault_id)

    try:
        vault_dao = VaultDao(session=db)
        encrypted_vault_data = await vault_dao.get_encrypted_vault_data(
            user_id=user_id, vault_id=vault.id
        )
        if encrypted_vault_data is None:
            raise HTTPException(404, detail="Vault not found")

        content = encrypted_vault_data.model_dump_json(indent=4)
        date = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = quote(f"{encrypted_vault_data.name}_{date}.json")

        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "Unexpected error while downloading vault; user_id=%s vault_id=%s",
            user_id,
            vault_id,
        )
        raise HTTPException(500, detail="Internal server error")
