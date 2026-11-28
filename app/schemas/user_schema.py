from pydantic import BaseModel, EmailStr
from datetime import datetime
from app.schemas.types import Username, Password
from pydantic import Field


class UserCreate(BaseModel):
    email: EmailStr
    username: Username
    password: Password
    storage_usage: int = 0
    seconds_played: int = 0
    profilepic_image_url: str = ''
    profilepic_image_size: int = 0
    profilepic_image_public_id: str = ''


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    username: Username | None = None
    password: Password | None = None
    last_room_enter_at: datetime | None = None
    seconds_played: int | None = None


class EmailRequest(BaseModel):
    to_email: EmailStr
    subject: str
    body: str


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    password: Password


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    username: Username
    storage_usage: int
    seconds_played: int
    profilepic_image_url: str
    created_at: datetime
    updated_at: datetime

    model_config = {'from_attributes': True}
