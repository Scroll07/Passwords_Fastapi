from pydantic import BaseModel

class UserData(BaseModel):
    username: str
    password_hash: str
    telegram_id: int | None

