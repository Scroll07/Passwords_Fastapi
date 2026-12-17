from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.logger import get_logger
from backend.dao.session_dao import SessionDao
from backend.dao.userDao import UserDao
from backend.dependencies import get_db
from backend.schemas.db_schema import SessionType, UserData, UserFields
from backend.schemas.jwt import JWTDecodedData
from backend.schemas.server_requests import LoginRequest, WebChangePasswordSchema
from backend.schemas.server_responses import ApiResponse
from backend.services.cookies import add_bearer_cookie, add_refresh_cookie
from backend.services.jwt_service import JWT_Service, create_token_and_session, get_jwt_service
from backend.services.secrets import hash_password, verify_password
from backend.web_dependencies import (
    verify_web_refresh_token,
    verify_web_user,
    web_validate_change_passwords,
)

logger = get_logger(__name__)

web_users = APIRouter()


@web_users.post("/login", response_model=ApiResponse[None])
async def web_login_post(
    user_data: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    jwt_service: JWT_Service = Depends(get_jwt_service),
):
    try:
        dao = UserDao(db)
        user = await dao.get_user_by_field(UserFields.USERNAME, user_data.username)
        if not user or not verify_password(user_data.password, user.password_hash):
            raise HTTPException(401, detail="Invalid username or password")

        bearer_token = await create_token_and_session(
            session=db,
            jwt_service=jwt_service,
            user_id=user.id,
            token_type=SessionType.BEARER,
        )
        refresh_token = await create_token_and_session(
            session=db,
            jwt_service=jwt_service,
            user_id=user.id,
            token_type=SessionType.REFRESH,
        )

        add_bearer_cookie(response=response, jwt_service=jwt_service, value=bearer_token.token)
        add_refresh_cookie(response=response, jwt_service=jwt_service, value=refresh_token.token)

        await db.commit()

        return ApiResponse(
            ok=True,
            detail="Login successful",
        )

    except HTTPException as e:
        logger.warning(e)
        raise
    except Exception as e:
        logger.exception(e)
        raise HTTPException(500, detail="Internal server error")


@web_users.post("/logout", response_class=RedirectResponse)
async def web_logout(
    db: AsyncSession = Depends(get_db),
    data: JWTDecodedData = Depends(verify_web_user),
):
    user_id = int(data.sub)
    session_dao = SessionDao(session=db)
    await session_dao.make_unactive_session(user_id=user_id)
    active_vault_sessions = await session_dao.get_active_user_sessions(
        user_id=user_id,
        session_type=SessionType.VAULT,
    )
    for session in active_vault_sessions:
        session.is_active = False

    await db.commit()

    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie(key="bearer_token", httponly=True, samesite="lax")
    response.delete_cookie(key="refresh_token", httponly=True, samesite="lax")
    response.delete_cookie(key="vault_token", httponly=True, samesite="lax")

    return response


@web_users.post("/refresh", response_model=ApiResponse[None])
async def web_refresh_get(
    response: Response,
    token_data: JWTDecodedData = Depends(verify_web_refresh_token),
    db: AsyncSession = Depends(get_db),
    jwt_service: JWT_Service = Depends(get_jwt_service),
):
    try:
        user_id = int(token_data.sub)
        bearer_token = await create_token_and_session(
            session=db,
            jwt_service=jwt_service,
            user_id=user_id,
            token_type=SessionType.BEARER,
        )
        refresh_token = await create_token_and_session(
            session=db,
            jwt_service=jwt_service,
            user_id=user_id,
            token_type=SessionType.REFRESH,
        )

        add_bearer_cookie(response=response, jwt_service=jwt_service, value=bearer_token.token)
        add_refresh_cookie(response=response, jwt_service=jwt_service, value=refresh_token.token)

        await db.commit()

        return ApiResponse(
            ok=True,
            detail="Tokens refreshed successfully",
        )

    except HTTPException as e:
        logger.warning(e)
        raise
    except Exception as e:
        logger.exception(e)
        raise HTTPException(500, detail="Internal server error")


@web_users.post("/change-password", response_model=ApiResponse[None])
async def web_change_password(
    data: WebChangePasswordSchema = Depends(web_validate_change_passwords),
    db: AsyncSession = Depends(get_db),
):
    try:
        dao = UserDao(session=db)
        user = await dao.get_user_by_field(field=UserFields.USERNAME, value=data.username)
        if user is None:
            logger.warning("User with username=%s does not exist", data.username)
            raise HTTPException(404, detail="User not found")

        if not verify_password(password=data.current_password, password_hash=user.password_hash):
            raise HTTPException(401, detail="Invalid current password")

        new_hash = hash_password(password=data.new_password)
        await dao.change_password(user=user, new_hash=new_hash)

        return ApiResponse(
            ok=True,
            detail="Password changed successfully",
        )

    except HTTPException as e:
        logger.warning(e)
        raise
    except Exception as e:
        logger.exception(e)
        raise HTTPException(500, detail="Internal server error")


@web_users.get("/me", response_model=ApiResponse[UserData])
async def web_me(
    data: JWTDecodedData = Depends(verify_web_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = int(data.sub)
    dao = UserDao(session=db)
    user_data = await dao.get_user_data(user_id=user_id)
    if not user_data:
        raise HTTPException(404, detail="User not found")

    return ApiResponse(
        ok=True,
        detail="User profile retrieved successfully",
        data=user_data,
    )
