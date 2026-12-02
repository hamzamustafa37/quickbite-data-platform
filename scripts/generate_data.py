
import sys
import random
from pathlib import Path
from decimal import Decimal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from faker import Faker
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.models.customer import CustomerDB
from app.models.product import ProductDB
from app.models.order import OrderDB

fake = Faker()
random.seed(42)
Faker.seed(42)

CUSTOMER_TARGET = 500
PRODUCT_TARGET = 100
ORDER_TARGET = 5000

BATCH_SIZE = 500


def generate_customers(db: Session):
    existing = db.query(CustomerDB).all()
    remaining = CUSTOMER_TARGET - len(existing)

    if remaining <= 0:
        print("Customer target already reached.")
        return

    next_id = max(
        [c.customer_id for c in existing], default=0
    ) + 1

    records = []

    for customer_id in range(next_id, next_id + remaining):
        records.append(
            CustomerDB(
                customer_id=customer_id,
                first_name=fake.first_name(),
                last_name=fake.last_name(),
                email=f"customer{customer_id}@quickbite.com",
                is_deleted=False
            )
        )

    db.bulk_save_objects(records)
    print(f"Generated {len(records)} customers")


def generate_products(db: Session):
    existing = db.query(ProductDB).all()
    remaining = PRODUCT_TARGET - len(existing)

    if remaining <= 0:
        print("Product target already reached.")
        return

    next_id = max(
        [p.product_id for p in existing], default=0
    ) + 1

    categories = [
        "Burgers", "Pizza", "Drinks",
        "Desserts", "Sandwiches"
    ]

    records = []

    for product_id in range(next_id, next_id + remaining):
        records.append(
            ProductDB(
                product_id=product_id,
                product_name=fake.catch_phrase(),
                category=random.choice(categories),
                unit_price=Decimal(
                    str(round(random.uniform(5, 50), 2))
                ),
                stock_quantity=random.randint(20, 500),
                is_active=True
            )
        )

    db.bulk_save_objects(records)
    print(f"Generated {len(records)} products")


def generate_orders(db: Session):
    existing_count = db.query(OrderDB).count()
    remaining = ORDER_TARGET - existing_count

    if remaining <= 0:
        print("Order target already reached.")
        return

    customers = [
        row[0] for row in
        db.query(CustomerDB.customer_id).all()
    ]

    products = db.query(ProductDB).all()

    if not customers or not products:
        raise ValueError("Customers or products are missing.")

    next_id = (
        db.query(OrderDB.order_id).order_by(
            OrderDB.order_id.desc()
        ).first()
    )

    next_id = next_id[0] + 1 if next_id else 1

    product_lookup = {
        p.product_id: p for p in products
    }

    records = []

    for order_id in range(next_id, next_id + remaining):

        customer_id = random.choice(customers)
        product = random.choice(products)
        quantity = random.randint(1, 5)

        records.append(
            OrderDB(
                order_id=order_id,
                customer_id=customer_id,
                product_id=product.product_id,
                quantity=quantity,
                unit_price=product.unit_price,
                total_amount=product.unit_price * quantity,
                order_status=random.choice([
                    "PLACED",
                    "SHIPPED",
                    "DELIVERED",
                    "CANCELLED"
                ])
            )
        )

        if len(records) == BATCH_SIZE:
            db.bulk_save_objects(records)
            records.clear()

    if records:
        db.bulk_save_objects(records)

    print(f"Generated {remaining} orders")


def main():

    db = SessionLocal()

    try:
        generate_customers(db)
        generate_products(db)

        # Make generated customers and products available
        # before generating orders.
        db.flush()

        generate_orders(db)

        db.commit()

        print("\nBulk data generation completed!")

        print("Customers:", db.query(CustomerDB).count())
        print("Products:", db.query(ProductDB).count())
        print("Orders:", db.query(OrderDB).count())

    except Exception as error:
        db.rollback()
        print("Generation failed:", error)
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
