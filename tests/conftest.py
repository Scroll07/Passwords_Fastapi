import pytest

from backend.core.settings import Settings, get_test_variables
from backend.services.jwt_service import JWT_Service, get_jwt_service
from backend.services.secrets import DekFernet

T = get_test_variables() # Test Variables



@pytest.fixture(autouse=True)
def mock_secret_key(monkeypatch):
    monkeypatch.setattr(Settings, "SECRET_KEY", T.TEST_SECRET_KEY)

@pytest.fixture
def jwt_service() -> JWT_Service:
    return get_jwt_service()

@pytest.fixture
def dek_fernet() -> DekFernet:
    return DekFernet()