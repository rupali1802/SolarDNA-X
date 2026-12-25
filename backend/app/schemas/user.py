from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_phone(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = "".join(ch for ch in v.strip() if ch.isdigit() or ch == "+")
    if not cleaned:
        return None
    digits = cleaned.lstrip("+")
    if not digits.isdigit() or not (10 <= len(digits) <= 15):
        raise ValueError("Enter a valid mobile number with 10 to 15 digits (e.g. +919876543210)")
    return cleaned


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    full_name: str
    user_id: int
    phone_number: Optional[str] = None


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=120)
    phone_number: Optional[str] = Field(default=None, max_length=32)
    password: str = Field(min_length=8)
    role: str = Field(pattern="^(ADMIN|OPERATOR)$")

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        return _clean_phone(v)


class UserPhoneUpdate(BaseModel):
    phone_number: Optional[str] = Field(default=None, max_length=32)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        return _clean_phone(v)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str
    phone_number: Optional[str] = None
    is_active: bool
    created_at: datetime
    role: Optional[str] = None

    @classmethod
    def from_orm_user(cls, user):
        return cls(
            id=user.id, full_name=user.full_name, email=user.email,
            phone_number=getattr(user, "phone_number", None),
            is_active=user.is_active, created_at=user.created_at,
            role=user.role.name.value if user.role else None,
        )
