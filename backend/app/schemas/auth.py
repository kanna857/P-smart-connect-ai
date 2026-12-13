"""Pydantic schemas for Supabase authentication and session management."""

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    email_redirect_to: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshSessionRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class ResendVerificationRequest(BaseModel):
    email: EmailStr
    email_redirect_to: str | None = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    redirect_to: str | None = None


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


class AuthUserSummary(BaseModel):
    id: str
    email: str | None = None
    full_name: str | None = None
    email_verified: bool = False


class AuthSessionTokens(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int | None = None
    expires_at: int | None = None


class AuthResponse(BaseModel):
    user: AuthUserSummary
    session: AuthSessionTokens | None = None
    requires_email_verification: bool = False
    message: str


class MessageResponse(BaseModel):
    message: str
