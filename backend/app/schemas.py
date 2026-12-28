"""Request bodies. Prices arrive as text so any local format works."""

from pydantic import BaseModel, EmailStr, Field


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class Registration(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class EmailOnly(BaseModel):
    email: EmailStr


class TokenOnly(BaseModel):
    token: str = Field(max_length=100)


class PasswordReset(TokenOnly):
    password: str = Field(min_length=10, max_length=128)


class NewProduct(BaseModel):
    url: str = Field(min_length=8, max_length=2000)
    name: str = Field("", max_length=200)
    selector: str = Field("", max_length=300)
    target: str = Field("", max_length=20)


class ProductChange(BaseModel):
    """Only the fields sent are changed."""

    target: str | None = Field(None, max_length=20)  # empty clears the target
    name: str | None = Field(None, max_length=200)
    selector: str | None = Field(None, max_length=300)  # empty means detect automatically
