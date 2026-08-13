from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

# GENDER

class GenderEnum(str, Enum):
    male = "male"
    female = "female"
    other = "other"

# CLASSROOM RESPONSE

class ClassroomResponse(BaseModel):
    id: int
    class_code: str
    class_name: str
    max_students: int
    status: str
    model_config = ConfigDict(
        from_attributes=True
    )

# STUDENT CREATE

class StudentCreate(BaseModel):

    student_code: str = Field(
        min_length=3,
        max_length=20
    )

    full_name: str = Field(
        min_length=2,
        max_length=100
    )

    email: EmailStr

    age: int = Field(
        ge=16,
        le=60
    )

    gender: GenderEnum

    class_id: int = Field(
        ge=1
    )

    @field_validator("student_code", "full_name")
    @classmethod
    def strip_text(cls, value: str):
        value = value.strip()
        if not value:
            raise ValueError("Không được để trống")
        return value

# STUDENT UPDATE

class StudentUpdate(BaseModel):
    student_code: str | None = Field(
        default=None,
        min_length=3,
        max_length=20
    )

    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    email: EmailStr | None = None

    age: int | None = Field(
        default=None,
        ge=16,
        le=60
    )

    gender: GenderEnum | None = None

    class_id: int | None = Field(
        default=None,
        ge=1
    )

    @field_validator("student_code", "full_name")
    @classmethod
    def strip_text(cls, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Không được để trống")
        return value

# STUDENT RESPONSE

class StudentResponse(BaseModel):
    id: int
    student_code: str
    full_name: str
    email: EmailStr
    age: int
    gender: GenderEnum
    class_id: int

    classroom: ClassroomResponse

    model_config = ConfigDict(
        from_attributes=True
    )

# API RESPONSE ENVELOPE

class APIResponse(BaseModel):

    statusCode: int
    message: str
    data: object | None
    error: object | None
    timestamp: str
    path: str