
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.customer import CustomerDB
from app.schemas.customer_schema import CustomerCreate, CustomerUpdate


def get_all_customers(db: Session):
    return (
        db.query(CustomerDB)
        .filter(CustomerDB.is_deleted == False)
        .all()
    )


def get_customer_by_id(db: Session, customer_id: int):
    customer = (
        db.query(CustomerDB)
        .filter(
            CustomerDB.customer_id == customer_id,
            CustomerDB.is_deleted == False
        )
        .first()
    )

    if not customer:
        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    return customer



def create_customer(db: Session, customer: CustomerCreate):

    existing_customer = (
        db.query(CustomerDB)
        .filter(
            CustomerDB.customer_id == customer.customer_id
        )
        .first()
    )

    if existing_customer:
        raise HTTPException(
            status_code=409,
            detail="Customer ID already exists"
        )

    existing_email = (
        db.query(CustomerDB)
        .filter(CustomerDB.email == customer.email)
        .first()
    )

    if existing_email:
        raise HTTPException(
            status_code=409,
            detail="Email already exists"
        )

    new_customer = CustomerDB(**customer.model_dump())

    try:
        db.add(new_customer)
        db.commit()
        db.refresh(new_customer)

        return new_customer

    except Exception:
        db.rollback()
        raise


def update_customer(db: Session, customer_id: int, customer: CustomerCreate):
    existing_customer = get_customer_by_id(db, customer_id)

    for key, value in customer.model_dump().items():
        setattr(existing_customer, key, value)

    db.commit()
    db.refresh(existing_customer)

    return existing_customer


def patch_customer(db: Session, customer_id: int, updates: CustomerUpdate):
    existing_customer = get_customer_by_id(db, customer_id)

    update_data = updates.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(existing_customer, key, value)

    db.commit()
    db.refresh(existing_customer)

    return existing_customer


def soft_delete_customer(db: Session, customer_id: int):
    customer = get_customer_by_id(db, customer_id)

    customer.is_deleted = True
    customer.deleted_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(customer)

    return customer
