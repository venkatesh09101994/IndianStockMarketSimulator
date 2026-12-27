from datetime import datetime
from pydantic import BaseModel, EmailStr, Field

class UserSignup(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class UserOut(BaseModel):
    id: int
    name: str
    email: str
    created_at: datetime
    cash_balance: float      # in Rupees
    starting_balance: float  # in Rupees
    realized_pnl_total: float # in Rupees

    class Config:
        from_attributes = True

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = 'bearer'
    user: UserOut
