import pytest

from backend.core.settings import Settings
from backend.services.jwt_service import JWT_Service, get_jwt_service

TEST_SECRET_KEY = "wjeQv9BfnQYKPSB-gjvmfujfh3jri3j0"


@pytest.fixture(autouse=True)
def mock_secret_key(monkeypatch):
    monkeypatch.setattr(Settings, "SECRET_KEY", TEST_SECRET_KEY)

@pytest.fixture
def jwt_service(mock_secret_key) -> JWT_Service:
    return get_jwt_service()