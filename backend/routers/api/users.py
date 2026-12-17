from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api_dependencies import validate_change_passwords, verify_refresh_token, verify_user
from backend.dao.session_dao import SessionDao
from backend.schemas.server_requests import (
    ChangePasswordSchema,
    LoginRequest,
    RegisterRequestData,
)
from backend.services.jwt_service import JWT_Service, create_token_and_session, get_jwt_service
from backend.dao.role_dao import RoleDAO
from backend.schemas.jwt import JWTDecodedData
from backend.schemas.db_schema import UserFields, UserRoles, CreateUserInDb, SessionType, UserData
from backend.schemas.server_responses import (
    ApiResponse,
    TokenPairData,
)
from backend.dependencies import get_db
from backend.dao.userDao import UserDao
from backend.services.secrets import hash_password, verify_password
from backend.core.logger import get_logger

logger = get_logger(__name__)

api_users = APIRouter()

# ==============================
#            API
# ==============================
@api_users.post("/register", status_code=201, response_model=ApiResponse[None])
async def register_post(
    user_data: RegisterRequestData,
    db: AsyncSession = Depends(get_db),
):
    try:
        user_dao = UserDao(db)

        exist_username = await user_dao.get_user_by_field(
            UserFields.USERNAME, user_data.username
        )
        if exist_username:
            raise HTTPException(409, detail="Username is already taken")

        if user_data.telegram_id is not None:
            exist_telegram_id = await user_dao.get_user_by_field(
                UserFields.TELEGRAM_ID, user_data.telegram_id
            )
            if exist_telegram_id:
                raise HTTPException(409, detail="Telegram ID is already registered")

        role_dao = RoleDAO(session=db)
        user_role = await role_dao.get_role(role_name=UserRoles.USER)
        if not user_role:
            logger.error("Cant get user role for register")
            raise HTTPException(500, detail="Internal server error")

        password_hash = hash_password(user_data.password)
        create_data = CreateUserInDb(
            username=user_data.username,
            password_hash=password_hash,
            telegram_id=user_data.telegram_id,
        )
        await user_dao.create_user(user_data=create_data, role_id=user_role.id)

        response = ApiResponse(
            ok=True,
            detail="User registered successfully",
        )
        await db.commit()
        return response

    except HTTPException as e:
        logger.warning(e)
        raise e
    except Exception as e:
        logger.exception(e)
        raise HTTPException(500, detail="Internal server error")


@api_users.post("/login", response_model=ApiResponse[TokenPairData])
async def login_post(
    user_data: LoginRequest,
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

        response = ApiResponse(
            ok=True,
            detail="Login successful",
            data=TokenPairData(
                bearer_token=bearer_token,
                refresh_token=refresh_token,
            ),
        )
        await db.commit()
        return response

    except HTTPException as e:
        logger.warning(e)
        raise e
    except Exception as e:
        logger.exception(e)
        raise HTTPException(500, detail="Internal server error")


@api_users.post("/logout", response_model=ApiResponse[None])
async def logout(
    db: AsyncSession = Depends(get_db),
    data: JWTDecodedData = Depends(verify_user),
):
    session_dao = SessionDao(session=db)

    await session_dao.make_unactive_session(user_id=int(data.sub))
    await db.commit()

    return ApiResponse(
        ok=True,
        detail="Logout successful",
    )


@api_users.post("/refresh", response_model=ApiResponse[TokenPairData])
async def refresh_get(
    data: JWTDecodedData = Depends(verify_refresh_token),
    db: AsyncSession = Depends(get_db),
    jwt_service: JWT_Service = Depends(get_jwt_service),
):
    try:
        bearer_token = await create_token_and_session(
            session=db,
            jwt_service=jwt_service,
            user_id=int(data.sub),
            token_type=SessionType.BEARER,
        )
        refresh_token = await create_token_and_session(
            session=db,
            jwt_service=jwt_service,
            user_id=int(data.sub),
            token_type=SessionType.REFRESH,
        )

        response = ApiResponse(
            ok=True,
            detail="Tokens refreshed successfully",
            data=TokenPairData(
                bearer_token=bearer_token,
                refresh_token=refresh_token,
            ),
        )

        await db.commit()
        return response

    except Exception as e:
        logger.exception(e)
        raise HTTPException(500, detail="Internal server error")


@api_users.post("/change-password", response_model=ApiResponse[None])
async def api_change_password(
    data: ChangePasswordSchema = Depends(validate_change_passwords),
    user_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        dao = UserDao(session=db)
        user_id = int(user_data.sub)
        user = await dao.get_user_by_field(field=UserFields.ID, value=user_id)
        if user is None:
            logger.warning(f"User with user_id={user_id} does not exist")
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
        raise e
    except Exception as e:
        logger.exception(e)
        raise HTTPException(500, detail="Internal server error")


@api_users.post("/users/me/deactivate", response_model=ApiResponse[None])
async def api_unactive_user(
    user_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        dao = UserDao(session=db)
        user = await dao.get_user_by_field(field=UserFields.ID, value=int(user_data.sub))
        if user is None:
            logger.warning(f"User with user_id={user_data.sub} does not exist")
            raise HTTPException(404, detail="User not found")

        if not user.is_active:
            logger.warning(f"User with user_id={user_data.sub} already deactivated")
            raise HTTPException(409, detail="Account is already deactivated")

        user.is_active = False
        await db.commit()

        return ApiResponse(
            ok=True,
            detail="Account deactivated successfully",
        )

    except HTTPException as e:
        logger.warning(e)
        raise e
    except Exception as e:
        logger.exception(e)
        raise HTTPException(500, detail="Internal server error")


@api_users.post("/users/me/delete", response_model=ApiResponse[None])
async def api_delete_user(
    user_data: JWTDecodedData = Depends(verify_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        user_id = int(user_data.sub)
        dao = UserDao(session=db)
        user = await dao.delete_user(user_id=user_id)
        if user is None:
            raise HTTPException(404, detail="User not found")

        await db.commit()

        return ApiResponse(
            ok=True,
            detail="Account deleted successfully",
        )

    except HTTPException as e:
        logger.warning(e)
        raise e
    except Exception as e:
        logger.exception(e)
        raise HTTPException(500, detail="Internal server error")


@api_users.get("/me", response_model=ApiResponse[UserData])
async def web_me(
    data: JWTDecodedData = Depends(verify_user),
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
