
from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    Boolean,
    DateTime
)
from datetime import datetime, timezone

from app.database.connection import Base


class ProductDB(Base):

    __tablename__ = "products"

    product_id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    product_name = Column(String(150), nullable=False)

    category = Column(String(100), nullable=False)

    unit_price = Column(Numeric(10, 2), nullable=False)

    stock_quantity = Column(Integer, nullable=False, default=0)

    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )
