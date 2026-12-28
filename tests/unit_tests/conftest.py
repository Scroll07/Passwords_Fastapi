from datetime import timedelta, datetime
import pytest

from backend.schemas.db_schema import SessionType
from backend.schemas.jwt import JWTDecodedData
from backend.services.jwt_service import JWT_Service


@pytest.fixture
def access_token(jwt_service: JWT_Service) -> str:
    expires = datetime.now() + timedelta(minutes=15)
    data = JWTDecodedData(
        sub="user_id",
        sid=0,
        exp=int(expires.timestamp()),
        type=SessionType.BEARER
    )
    token = jwt_service.create_token(data=data)
    return token.token