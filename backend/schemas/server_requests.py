

from pydantic import BaseModel, Field, field_validator


class DownloadRequest(BaseModel):
    backup_id: int
    
class DeleteRequest(BaseModel):
    backup_id: int

class UploadRequest(BaseModel):
    name: str = Field(max_length=24)
    rows_count: int

class LoginRequest(BaseModel):
    username: str = Field(min_length=4, max_length=32)
    password: str = Field(min_length=4, max_length=32)
    
    @field_validator("username")
    def validate_username(cls, value: str) -> str:
        if " " in value:
            raise ValueError("Username should be without spaces")
        return value

    @field_validator("password")
    def validate_password(cls, value: str) -> str:
        if " " in value:
            raise ValueError("Password should be without spaces")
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
    
    @field_validator("password")
    def validate_password(cls, value: str) -> str:
        if " " in value:
            raise ValueError("Password should be without spaces")
        return value

class CreateVaultDataRequest(BaseModel):
    name: str
    salt: str
    encrypted_dek: str

    @field_validator('name')
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not (1 < len(value) < 32):
            raise ValueError("Wrong length of vault name")
        return value
    
class PullRequestData(BaseModel):
    vault_id: int
    version: int | None
    force: bool

class PushRequestData(BaseModel):
    id: int | None
    name: str
    salt: str
    entries: int
    encrypted_dek: str
    encrypted_passwords: str
    version: int
    force: bool
    
class ChangePasswordSchema(BaseModel):
    current_password: str
    new_password: str

class WebChangePasswordSchema(ChangePasswordSchema):
    # current_password: str
    # new_password: str
    username: str