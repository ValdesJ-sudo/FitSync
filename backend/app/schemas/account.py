from datetime import date, datetime, timezone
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


class FoodCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    calories_per_100g: Decimal = Field(ge=0, le=900, decimal_places=2)
    protein_g_per_100g: Decimal = Field(ge=0, le=100, decimal_places=2)
    carbohydrates_g_per_100g: Decimal = Field(ge=0, le=100, decimal_places=2)
    fat_g_per_100g: Decimal = Field(ge=0, le=100, decimal_places=2)

    @field_validator("name")
    @classmethod
    def trim_food_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El nombre del alimento no puede estar vacío.")
        return cleaned


class FoodResponse(BaseModel):
    id: UUID
    name: str
    calories_per_100g: float
    protein_g_per_100g: float
    carbohydrates_g_per_100g: float
    fat_g_per_100g: float


class MealItemCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    food_id: UUID
    quantity_g: Decimal = Field(gt=0, le=5000, decimal_places=2)


class MealCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    consumed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    items: list[MealItemCreateRequest] = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def trim_meal_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El nombre de la comida no puede estar vacío.")
        return cleaned

    @field_validator("consumed_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("La fecha de la comida debe incluir zona horaria.")
        return value.astimezone(timezone.utc)


class MealItemResponse(BaseModel):
    id: UUID
    food: FoodResponse
    quantity_g: float


class MealResponse(BaseModel):
    id: UUID
    name: str
    consumed_at: str
    items: list[MealItemResponse] = Field(default_factory=list)
    calories: float
    protein_g: float
    carbohydrates_g: float
    fat_g: float


class ExerciseCatalogResponse(BaseModel):
    id: UUID
    name: str
    muscle_group: str
    equipment: str


class RoutineExerciseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exercise_id: UUID
    target_sets: int | None = Field(default=None, gt=0, le=100)
    target_reps: int | None = Field(default=None, gt=0, le=1000)
    target_weight_kg: Decimal | None = Field(default=None, ge=0, le=1000)
    rest_seconds: int | None = Field(default=None, ge=0, le=3600)
    notes: str | None = Field(default=None, max_length=500)


class RoutineSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    is_archived: bool = False
    exercises: list[RoutineExerciseRequest] = Field(default_factory=list, max_length=100)

    @field_validator("name")
    @classmethod
    def trim_routine_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El nombre de la rutina no puede estar vacío.")
        return cleaned

    @field_validator("description")
    @classmethod
    def trim_routine_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class RoutineExerciseResponse(BaseModel):
    id: UUID
    exercise_id: UUID
    exercise_name: str
    position: int
    target_sets: int | None
    target_reps: int | None
    target_weight_kg: Decimal | None
    rest_seconds: int | None
    notes: str | None


class RoutineResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    is_archived: bool
    created_at: str
    updated_at: str
    exercises: list[RoutineExerciseResponse] = Field(default_factory=list)


class WorkoutSetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID | None = None
    reps: int | None = Field(default=None, gt=0, le=1000)
    weight_kg: Decimal | None = Field(default=None, ge=0, le=1000)


class WorkoutExerciseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID | None = None
    exercise_id: UUID | None = None
    name: str = Field(min_length=1, max_length=120)
    sets: list[WorkoutSetRequest] = Field(default_factory=list)


class WorkoutSessionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID | None = None
    name: str = Field(min_length=1, max_length=120)
    started_at: str
    ended_at: str | None = None
    notes: str = ""
    routine_id: UUID | None = None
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
    exercise_id: UUID | None = None
    name: str
    sets: list[WorkoutSetResponse] = Field(default_factory=list)


class WorkoutSessionResponse(BaseModel):
    id: UUID
    name: str
    started_at: str
    ended_at: str | None = None
    notes: str
    routine_id: UUID | None = None
    exercises: list[WorkoutExerciseResponse] = Field(default_factory=list)