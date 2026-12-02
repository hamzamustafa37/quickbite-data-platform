
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.customer_schema import (
    CustomerCreate,
    CustomerUpdate,
    CustomerResponse
)
from app.services import customer_service


router = APIRouter(
    prefix="/customers",
    tags=["Customers"]
)


@router.get("/", response_model=list[CustomerResponse])
def get_customers(db: Session = Depends(get_db)):
    customers = customer_service.get_all_customers(db)

    return customers


@router.post("/", response_model=CustomerResponse, status_code=201)
def create_customer(
    customer: CustomerCreate,
    db: Session = Depends(get_db)
):
    return customer_service.create_customer(db, customer)


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db)
):
    return customer_service.get_customer_by_id(db, customer_id)


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: int,
    customer: CustomerCreate,
    db: Session = Depends(get_db)
):
    return customer_service.update_customer(db, customer_id, customer)


@router.patch("/{customer_id}", response_model=CustomerResponse)
def patch_customer(
    customer_id: int,
    updates: CustomerUpdate,
    db: Session = Depends(get_db)
):
    return customer_service.patch_customer(db, customer_id, updates)


@router.delete("/{customer_id}")
def delete_customer(
    customer_id: int,
    db: Session = Depends(get_db)
):
    customer = customer_service.soft_delete_customer(db, customer_id)

    return {
        "message": "Customer soft deleted successfully",
        "customer_id": customer.customer_id,
        "is_deleted": customer.is_deleted,
        "deleted_at": customer.deleted_at
    }
