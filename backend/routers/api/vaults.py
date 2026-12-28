import base64
import datetime
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from cryptography.fernet import InvalidToken

from backend.core.logger import get_logger
from backend.api_dependencies import (
    verify_user,
    get_db,
    api__check_vault_exists,
    verify_vault_session,
)
from backend.models.model import Vaults
from backend.schemas.server_requests import (
    CreateVaultDataRequest,
    PullRequestData,
    PushRequestData,
    VaultNameModel
)
from backend.schemas.server_responses import (
    ApiResponse,
    CreateVaultResponse,
    DeleteVaultResponse,
    PullData,
    PushData,
    RenameVaultResponse,
    UnlockVaultData,
)
from backend.schemas.db_schema import SessionType
from backend.schemas.jwt import JWTDecodedData
from backend.dao.vaultDao import VaultDao, VaultFields
from backend.password_manager.core.crypto import (
    derive_key,
    decrypt_dek,
    decrypt_vault_passwords,
)
from backend.schemas.statuses import PullStatuses, PushStatuses, SortByVaults
from backend.schemas.vaults import EncryptedUserVault, VaultData
from backend.services.jwt_service import JWT_Service, create_token_and_session, get_jwt_service


class RequstVaultDependecie(BaseModel):
    vault: Vaults
    dek: bytes

    model_config = ConfigDict(arbitrary_types_allowed=True)


logger = get_logger(__name__)

api_vaults = APIRouter()


@api_vaults.post("/vaults/create", status_code=201, response_model=ApiResponse[CreateVaultResponse])
async def create_vault__router(
    payload: CreateVaultDataRequest,
    token_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    vault_name = payload.name

    logger.info("Create vault attempt; user_id=%s", user_id)
    try:
        vault_dao = VaultDao(session=db)
        vault = await vault_dao.get_vault_by_field(
            field=VaultFields.NAME, value=vault_name, user_id=user_id
        )
        if vault is not None:
            raise HTTPException(409, detail="Vault with this name already exists")

        encrypted_dek_bytes = payload.encrypted_dek.encode("ascii")
        new_vault = await vault_dao.create_vault(
            user_id=user_id,
            name=vault_name,
            encrypted_passwords="",
            salt=payload.salt,
            encrypted_dek=encrypted_dek_bytes,
        )

        return ApiResponse(
            ok=True,
            detail="Vault created successfully",
            data=CreateVaultResponse(vault_id=new_vault.id),
        )

    except ValidationError as e:
        logger.warning("Vault creation validation error; user_id=%s", user_id)
        raise HTTPException(422, detail=e.errors()[0]["msg"])
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected error while creating vault; user_id=%s", user_id)
        raise HTTPException(500, detail="Internal server error")


@api_vaults.get("/vaults", response_model=ApiResponse[list[VaultData]])
async def get_user_vaults__router(
    token_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
    sort_by: SortByVaults = Query(SortByVaults.CREATED_AT),
):
    user_id = int(token_data.sub)
    dao = VaultDao(session=db)

    try:
        vaults = await dao.get_user_vaults(user_id=user_id)

        vaults_list = [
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
        vaults_list.sort(key=lambda b: getattr(b, sort_by))

        return ApiResponse(
            ok=True,
            detail="Vaults retrieved successfully",
            data=vaults_list,
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected error while fetching user vaults; user_id=%s", user_id)
        raise HTTPException(500, detail="Internal server error")


@api_vaults.get("/vaults/{vault_id}", response_model=ApiResponse[VaultData])
async def get_user_vault__router(
    vault_id: int,
    token_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)

    try:
        dao = VaultDao(session=db)
        vault = await dao.get_vault_by_field(field=VaultFields.ID, value=vault_id, user_id=user_id)
        if vault is None:
            raise HTTPException(404, detail="Vault not found")

        vault_data = VaultData.model_validate(vault)

        return ApiResponse(
            ok=True,
            detail="Vault retrieved successfully",
            data=vault_data,
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected error while fetching user vault; user_id=%s", user_id)
        raise HTTPException(500, detail="Internal server error")


@api_vaults.post("/vaults/{vault_id}/delete", response_model=ApiResponse[DeleteVaultResponse])
async def delete_vault__router(
    vault_id: int,
    token_data: JWTDecodedData = Depends(verify_user),
    vault: Vaults = Depends(api__check_vault_exists),
    db: AsyncSession = Depends(get_db),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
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


@api_vaults.post("/vaults/{vault_id}/rename", response_model=ApiResponse[RenameVaultResponse])
async def rename_vault__router(
    vault_id: int,
    new_name: str = Body(min_length=1),
    vault: Vaults = Depends(api__check_vault_exists),
    db: AsyncSession = Depends(get_db),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
):
    logger.info("Rename vault attempt; vault_id=%s", vault_id)
    
    try:
        vault_name_model = VaultNameModel(new_name=new_name)
        old_name = vault.name
        vault.name = vault_name_model.new_name
        vault.version += 1
        await db.commit()

        logger.info("Vault renamed; vault_id=%s", vault_id)

        return ApiResponse(
            ok=True,
            detail="Vault renamed successfully",
            data=RenameVaultResponse(
                vault_id=vault.id,
                old_vault_name=old_name,
                new_vault_name=vault_name_model.new_name,
            ),
        )

    except ValidationError as e:
        raise HTTPException(422, detail=e.errors()[0]["msg"])
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected error while renaming vault; vault_id=%s", vault_id)
        raise HTTPException(500, detail="Internal server error")


@api_vaults.post("/vaults/{vault_id}/change-pin", response_model=ApiResponse[None])
async def change_pin__router(
    vault_id: int,
    vault: Vaults = Depends(api__check_vault_exists),
    token_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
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

@api_vaults.post("/vaults/{vault_id}/download")
async def download_vault__router(
    vault_id: int,
    vault: Vaults = Depends(api__check_vault_exists),
    token_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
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
        filename = f"{encrypted_vault_data.name}_{date}.json"

        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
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


@api_vaults.post("/vaults/{vault_id}/status", response_model=ApiResponse[None])
async def status_vault__router(
    vault_id: int,
    vault_data: RequstVaultDependecie = Depends(verify_vault_session),
    token_data: JWTDecodedData = Depends(verify_user),
):
    logger.info("Vault status active; vault_id=%s", vault_id)
    return ApiResponse(
        ok=True,
        detail="Vault session is active",
    )


@api_vaults.post("/vaults/{vault_id}/unlock", response_model=ApiResponse[UnlockVaultData])
async def unlock_vault__router(
    vault_id: int,
    vault_master_password: str = Body(..., min_length=4),
    token_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
    jwt_service: JWT_Service = Depends(get_jwt_service),
):
    user_id = int(token_data.sub)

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
        await db.commit()

        return ApiResponse(
            ok=True,
            detail="Vault unlocked successfully",
            data=UnlockVaultData(vault_token=vault_token),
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


@api_vaults.post("/vaults/push", response_model=ApiResponse[PushData])
async def push_vault(
    payload: PushRequestData,
    response: Response,
    token_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    vault_id = payload.id

    vault_dao = VaultDao(session=db)
    if vault_id is None:
        vault_name = payload.name
        vault = await vault_dao.get_vault_by_field(
            field=VaultFields.NAME, value=vault_name, user_id=user_id
        )
        if vault is not None:
            raise HTTPException(409, detail="Vault with this name already exists")

        encrypted_dek_bytes = payload.encrypted_dek.encode()
        new_vault = await vault_dao.create_vault(
            user_id=user_id,
            name=vault_name,
            encrypted_passwords=payload.encrypted_passwords,
            salt=payload.salt,
            encrypted_dek=encrypted_dek_bytes,
        )

        return ApiResponse(
            ok=True,
            detail="Vault created and pushed successfully",
            data=PushData(
                vault_id=new_vault.id,
                status=PushStatuses.CREATED,
            ),
        )

    vault = await vault_dao.get_vault_by_field(
        field=VaultFields.ID, value=vault_id, user_id=user_id
    )
    if vault is None:
        response.status_code = status.HTTP_404_NOT_FOUND
        return ApiResponse(
            ok=False,
            detail="Vault not found",
            data=PushData(
                vault_id=vault_id,
                status=PushStatuses.NOT_FOUND,
            ),
        )

    if not payload.force:
        if payload.version == vault.version:
            return ApiResponse(
                ok=True,
                detail="Vault is already up to date",
                data=PushData(
                    vault_id=vault_id,
                    status=PushStatuses.UP_TO_DATE,
                ),
            )
        elif payload.version < vault.version:
            response.status_code = status.HTTP_409_CONFLICT
            return ApiResponse(
                ok=False,
                detail="Server has a newer vault version; use force=True to overwrite",
                data=PushData(
                    vault_id=vault_id,
                    status=PushStatuses.OUTDATED,
                ),
            )

    vault.name = payload.name
    vault.encrypted_passwords = payload.encrypted_passwords
    vault.version = payload.version
    vault.entries = payload.entries
    await db.commit()

    return ApiResponse(
        ok=True,
        detail="Vault pushed successfully",
        data=PushData(
            vault_id=vault_id,
            status=PushStatuses.PUSHED,
        ),
    )


@api_vaults.post("/vaults/{vault_id}/pull", response_model=ApiResponse[PullData])
async def pull_vault(
    vault_id: int,
    payload: PullRequestData,
    response: Response,
    token_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(token_data.sub)
    vault_dao = VaultDao(session=db)
    vault = await vault_dao.get_vault_by_field(
        field=VaultFields.ID, value=vault_id, user_id=user_id
    )
    if vault is None:
        response.status_code = status.HTTP_404_NOT_FOUND
        return ApiResponse(
            ok=False,
            detail="Vault not found",
            data=PullData(status=PullStatuses.NOT_FOUND),
        )

    if payload.version is None:
        payload.force = True

    if not payload.force:
        assert isinstance(payload.version, int)
        if payload.version == vault.version:
            return ApiResponse(
                ok=True,
                detail="Vault is already up to date",
                data=PullData(status=PullStatuses.UP_TO_DATE),
            )
        elif payload.version > vault.version:
            response.status_code = status.HTTP_409_CONFLICT
            return ApiResponse(
                ok=False,
                detail="Local vault version is ahead of server; push changes first",
                data=PullData(status=PullStatuses.LOCAL_AHEAD),
            )

    content = EncryptedUserVault.model_validate(vault, strict=False)

    return ApiResponse(
        ok=True,
        detail="Vault pulled successfully",
        data=PullData(
            vault_data=content,
            status=PullStatuses.PULLED,
        ),
    )
