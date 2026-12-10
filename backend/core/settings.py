from pathlib import Path
import os


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings:
    DB_HOST: str = os.getenv("DB_HOST", default="localhost")
    DB_PORT: str = os.getenv("DB_PORT", default="5432")
    DB_NAME: str = os.getenv("DB_NAME", default="test_db")
    DB_USER: str = os.getenv("DB_USER", default="test_user")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", default="test_pass")
    SECRET_KEY: str = os.getenv("SECRET_KEY", default="")
    SERVER_SECRET_KEY: str = os.getenv("SERVER_SECRET_KEY", default="")
    
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", default="test_token")
    
    APP_MODE: str = os.getenv("APP_MODE", default="development")
    ADMIN_USERNAME: str | None = os.getenv("ADMIN_USERNAME")
    ADMIN_PASSWORD: str | None = os.getenv("ADMIN_PASSWORD")
    

class TestVariables:
    TEST_USERNAME: str = "TestUser"
    TEST_USER_PASSWORD: str = 'Strong_password_123'
    TEST_TELEGRAM_ID: int = 1910592094
    TEST_ENGINE_URL: str = "postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db"
    TEST_SECRET_KEY = "wjeQv9BfnQYKPSB-gjvmfujfh3jri3j0"
    



def get_settings() -> Settings:
    return Settings()

def get_test_variables() -> TestVariables:
    return TestVariables()