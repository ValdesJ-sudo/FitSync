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


class WorkoutSetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID | None = None
    reps: int | None = Field(default=None, gt=0, le=1000)
    weight_kg: Decimal | None = Field(default=None, gt=0, le=1000)


class WorkoutExerciseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID | None = None
    name: str = Field(min_length=1, max_length=120)
    sets: list[WorkoutSetRequest] = Field(default_factory=list)


class WorkoutSessionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID | None = None
    name: str = Field(min_length=1, max_length=120)
    started_at: str
    ended_at: str | None = None
    notes: str = ""
    exercises: list[WorkoutExerciseRequest] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El nombre del entrenamiento no puede estar vacío.")
        return cleaned


class WorkoutSetResponse(BaseModel):
    id: UUID
    reps: int | None = None
    weight_kg: Decimal | None = None


class WorkoutExerciseResponse(BaseModel):
    id: UUID
    name: str
    sets: list[WorkoutSetResponse] = Field(default_factory=list)


class WorkoutSessionResponse(BaseModel):
    id: UUID
    name: str
    started_at: str
    ended_at: str | None = None
    notes: str
    exercises: list[WorkoutExerciseResponse] = Field(default_factory=list)