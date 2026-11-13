from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=255)

    @field_validator("password")
    @classmethod
    def password_utf8_size(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value


class TeacherRegisterRequest(RegisterRequest):
    confirm_password: str = Field(min_length=8, max_length=72)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.confirm_password:
            raise ValueError("Password and confirmation do not match")
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegistrationResponse(BaseModel):
    message: str
    verification_required: bool = True


class TeacherRegistrationResponse(RegistrationResponse):
    approval_status: str = "pending"


class EmailVerificationRequest(BaseModel):
    token: str = Field(min_length=20, max_length=256)


class VerificationResendRequest(BaseModel):
    email: EmailStr


class VerificationResponse(BaseModel):
    message: str
