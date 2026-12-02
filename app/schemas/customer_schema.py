
from pydantic import BaseModel, EmailStr, ConfigDict


class CustomerCreate(BaseModel):
    customer_id: int
    first_name: str
    last_name: str
    email: EmailStr


class CustomerUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_id: int
    first_name: str
    last_name: str
    email: EmailStr
    is_deleted: bool
