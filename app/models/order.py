
from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    DateTime,
    ForeignKey
)
from datetime import datetime, timezone

from app.database.connection import Base


class OrderDB(Base):

    __tablename__ = "orders"

    order_id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    customer_id = Column(
        Integer,
        ForeignKey("customers.customer_id"),
        nullable=False
    )

    product_id = Column(
        Integer,
        ForeignKey("products.product_id"),
        nullable=False
    )

    quantity = Column(Integer, nullable=False)

    unit_price = Column(Numeric(10, 2), nullable=False)

    total_amount = Column(Numeric(12, 2), nullable=False)

    order_status = Column(
        String(50),
        nullable=False,
        default="PLACED"
    )

    order_date = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )
