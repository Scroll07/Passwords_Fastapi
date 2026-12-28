import base64
import binascii
import string

from pydantic import BaseModel, Field, field_validator, model_validator
from backend.password_manager.schemas.passwords import Password


CYRILLIC_LETTERS = "абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
ALLOWED_SPECIAL_CHARS = " -_."
VAULT_NAME_CHARS_WHITELIST = frozenset(
    string.ascii_letters
    + CYRILLIC_LETTERS
    + string.digits
    + ALLOWED_SPECIAL_CHARS
)
CREDENTIALS_CHARS_WHITELIST = frozenset(
    string.ascii_letters
    + string.digits
    + "_"
)

class LoginRequest(BaseModel):
    username: str = Field(min_length=4, max_length=32)
    password: str = Field(min_length=4, max_length=32)
    
    @field_validator("username")
    def validate_username(cls, value: str) -> str:
        value = value.strip()
        if " " in value:
            raise ValueError("Username should be without spaces")
        if any(ch not in CREDENTIALS_CHARS_WHITELIST for ch in value):
            raise ValueError("Username contains invalid characters")
        return value

    @field_validator("password")
    def validate_password(cls, value: str) -> str:
        value = value.strip()
        if " " in value:
            raise ValueError("Password should be without spaces")
        if any(ch not in CREDENTIALS_CHARS_WHITELIST for ch in value):
            raise ValueError("Password contains invalid characters")
        return value

class RegisterRequestData(LoginRequest):
    # username: str = Field(min_length=4, max_length=32)
    # password: str = Field(min_length=4, max_length=32)
    telegram_id: int | None = Field(default=None)

    @field_validator("telegram_id")
    def validate_telegram_id(cls, value: int | None) -> int | None:
        if value is None:
            return value
        if not (6 < len(str(value)) < 16):
            raise ValueError("Wrong telegram id")
        return value

class CreateVaultDataRequest(BaseModel):
    name: str
    salt: str
    encrypted_dek: str

    @field_validator('name')
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not (1 < len(value) < 33):
            raise ValueError("Wrong length of new vault name")
        if any(ch not in VAULT_NAME_CHARS_WHITELIST for ch in value):
            raise ValueError("Vault name contains invalid characters")
        return value
    
    @field_validator("salt")
    def validate_salt(cls, value: str) -> str:
        if len(value) != 24:
            raise ValueError("Invalid salt length")
        try:
            raw = base64.urlsafe_b64decode(value)
        except (ValueError, binascii.Error):
            raise ValueError("Invalid salt format")

        if len(raw) != 16 or base64.urlsafe_b64encode(raw).decode("ascii") != value:
            raise ValueError("Invalid salt format")
        return value

    @field_validator("encrypted_dek")
    def validate_encrypted_dek(cls, value: str) -> str:
        if len(value) != 140:
            raise ValueError("Invalid encrypted_dek length")
        try:
            raw = base64.urlsafe_b64decode(value)
        except (ValueError, binascii.Error):
            raise ValueError("Invalid encrypted_dek format")

        if (
            len(raw) != 105
            or raw[0] != 0x80
            or base64.urlsafe_b64encode(raw).decode("ascii") != value
        ):
            raise ValueError("Invalid encrypted_dek format")
        return value

    
class PullRequestData(BaseModel):
    version: int | None = None
    force: bool = False

class PushRequestData(BaseModel):
    id: int | None = None
    name: str
    entries: int
    salt: str
    encrypted_dek: str
    encrypted_passwords: str
    version: int
    force: bool = False
    
    @field_validator("salt")
    def validate_salt(cls, value: str) -> str:
        if len(value) != 24:
            raise ValueError("Invalid salt length")
        try:
            raw = base64.urlsafe_b64decode(value)
        except (ValueError, binascii.Error):
            raise ValueError("Invalid salt format")

        if len(raw) != 16 or base64.urlsafe_b64encode(raw).decode("ascii") != value:
            raise ValueError("Invalid salt format")
        return value

    @field_validator("encrypted_dek")
    def validate_encrypted_dek(cls, value: str) -> str:
        if len(value) != 140:
            raise ValueError("Invalid encrypted_dek length")
        try:
            raw = base64.urlsafe_b64decode(value)
        except (ValueError, binascii.Error):
            raise ValueError("Invalid encrypted_dek format")

        if (
            len(raw) != 105
            or raw[0] != 0x80
            or base64.urlsafe_b64encode(raw).decode("ascii") != value
        ):
            raise ValueError("Invalid encrypted_dek format")
        return value
    
    @field_validator("encrypted_dek")
    def validate_encrypted_passwords(cls, value: str) -> str:
        try:
            base64.urlsafe_b64decode(value)
        except (ValueError, binascii.Error):
            raise ValueError("Invalid encrypted_dek format")
        return value
    
class ChangePasswordSchema(BaseModel):
    current_password: str = Field(min_length=1, max_length=32)
    new_password: str = Field(min_length=4, max_length=32)

    @field_validator("new_password")
    def validate_new_password(cls, value: str) -> str:
        if " " in value:
            raise ValueError("Password should be without spaces")
        return value

class WebChangePasswordSchema(ChangePasswordSchema):
    username: str = Field(min_length=4, max_length=32)

    @field_validator("username")
    def validate_username(cls, value: str) -> str:
        if " " in value:
            raise ValueError("Username should be without spaces")
        return value

class PasswordDataRequest(BaseModel):
    pas_data: Password
    gen: bool = False
    
    @model_validator(mode='after')
    def validate_pas_data(self) -> 'PasswordDataRequest':
        data = self.pas_data

        data.service = data.service.strip()
        data.username = data.username.strip()
        data.note = data.note.strip()

        if not (1 <= len(data.service) <= 128):
            raise ValueError('Service must be between 1 and 128 characters')

        if not (1 <= len(data.username) <= 128):
            raise ValueError('Username must be between 1 and 128 characters')

        if not self.gen and not (1 <= len(data.password) <= 256):
            raise ValueError('Password must be between 1 and 256 characters when gen is False')

        if len(data.note) > 1000:
            raise ValueError('Note must be at most 1000 characters')

        return self





class VaultNameModel(BaseModel):
    new_name: str
    
    @field_validator('new_name')
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not (1 < len(value) < 33):
            raise ValueError("Wrong length of new vault name")
        if any(ch not in VAULT_NAME_CHARS_WHITELIST for ch in value):
            raise ValueError("Vault name contains invalid characters")
        return value