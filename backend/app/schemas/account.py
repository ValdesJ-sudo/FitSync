from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class SignUpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)

    @field_validator("display_name")
    @classmethod
    def trim_display_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El nombre es obligatorio.")
        return cleaned


class SignInRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AuthenticatedUserResponse(BaseModel):
    id: UUID
    email: str | None


class AuthStateResponse(BaseModel):
    authenticated: bool
    user: AuthenticatedUserResponse | None


class ProfileResponse(BaseModel):
    id: UUID
    display_name: str
    unit_system: Literal["metric", "imperial"]
    goal_weight_kg: Decimal | None
    gym_name: str | None
    locale: str


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=100)
    unit_system: Literal["metric", "imperial"] | None = None
    goal_weight_kg: Decimal | None = Field(default=None, gt=0, le=1000)
    gym_name: str | None = Field(default=None, max_length=120)

    @field_validator("display_name", "gym_name")
    @classmethod
    def trim_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class WeightEntryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recorded_on: date
    weight_kg: Decimal = Field(gt=0, le=1000)


class WeightEntryResponse(BaseModel):
    id: UUID
    recorded_on: date
    weight_kg: Decimal