from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=256)
    display_name: str = Field(min_length=1, max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int


class MfaChallenge(BaseModel):
    mfa_required: bool = True
    mfa_token: str


class MfaVerifyIn(BaseModel):
    mfa_token: str
    code: str = Field(pattern=r"^\d{6}$")


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=200)


class MfaSetupOut(BaseModel):
    secret: str
    otpauth_uri: str


class MfaConfirmIn(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


class OrganizationOut(BaseModel):
    id: UUID
    name: str
    type: str
    role: str


class MeOut(BaseModel):
    id: UUID
    email: EmailStr
    display_name: str
    locale: str
    timezone: str
    persona: str | None
    preferences: dict
    mfa_enabled: bool
    organization: OrganizationOut


class OAuthIn(BaseModel):
    id_token: str = Field(min_length=20, max_length=8192)
    nonce: str | None = Field(default=None, max_length=256)


class PasswordResetRequestIn(BaseModel):
    email: EmailStr


class PasswordResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=12, max_length=256)


class ProfileUpdateIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    timezone: str | None = Field(default=None, max_length=64)
    locale: str | None = Field(default=None, pattern=r"^[a-z]{2}(-[A-Z]{2})?$")
    persona: str | None = Field(default=None, max_length=40)
    preferences: dict | None = None
