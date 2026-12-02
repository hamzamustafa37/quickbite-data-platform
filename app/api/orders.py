
import os
import json
import logging
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from azure.eventhub import EventHubProducerClient, EventData

from app.database.connection import get_db
from dotenv import load_dotenv

router = APIRouter(prefix="/orders", tags=["Orders"])
logger = logging.getLogger(__name__)


load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=True)

# -----------------------------------------
# GET /orders - Fetch existing orders
@router.get("")
def get_orders(
    updated_since: datetime | None = Query(default=None),
    limit: int = Query(default=500, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    if updated_since is not None:

        since = updated_since

        if since.tzinfo is None:
            since = since.replace(tzinfo=timezone.utc)

        since = since.astimezone(timezone.utc)

        params = {"since": since.isoformat()}

        where_clause = """
            WHERE julianday(updated_at) >= julianday(:since)
        """

        order_clause = """
            ORDER BY julianday(updated_at), order_id
        """

    else:
        params = {}
        where_clause = ""
        order_clause = "ORDER BY rowid"

    # Count ALL matching records before pagination
    total_count = db.execute(
        text(f"""
            SELECT COUNT(*)
            FROM orders
            {where_clause}
        """),
        params
    ).scalar_one()

    # Fetch only requested page
    rows = db.execute(
        text(f"""
            SELECT *
            FROM orders
            {where_clause}
            {order_clause}
            LIMIT :limit OFFSET :offset
        """),
        {
            **params,
            "limit": limit,
            "offset": offset
        }
    ).mappings().all()

    return {
        "orders": [dict(row) for row in rows],
        "count": len(rows),
        "total_count": total_count,
        "limit": limit,
        "offset": offset,
    }

# -----------------------------------------
# Order request model
# -----------------------------------------
class OrderCreate(BaseModel):
    order_id: int
    customer_id: int
    product_id: int
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(gt=0, decimal_places=2)
    order_status: str = "PLACED"


# -----------------------------------------
# Publish event to Microsoft Fabric
# -----------------------------------------
def publish_order_event(order_data: dict):
    connection_string = os.environ.get(
        "EVENTHUB_CONNECTION_STRING"
    )

    if not connection_string:
        raise RuntimeError(
            "EVENTHUB_CONNECTION_STRING is not configured"
        )

    producer = EventHubProducerClient.from_connection_string(
        conn_str=connection_string
    )

    with producer:
        batch = producer.create_batch()
        batch.add(EventData(json.dumps(order_data)))
        producer.send_batch(batch)


# -----------------------------------------
# POST /orders - Create and publish order
# -----------------------------------------
@router.post("", status_code=201)
def create_order(
    order: OrderCreate,
    db: Session = Depends(get_db),
):
    total_amount = order.quantity * order.unit_price
    order_date = datetime.now(timezone.utc).isoformat()
    event_id = str(uuid4())

    order_data = {
        **order.model_dump(mode="json"),
        "total_amount": float(total_amount),
        "order_date": order_date,
        "event_type": "order_created",
        "event_id": event_id,
    }

    try:
        # 1. Save order in SQLite
        db.execute(
            text("""
                INSERT INTO orders (
                    order_id, customer_id, product_id,
                    quantity, unit_price, total_amount,
                    order_status, order_date
                )
                VALUES (
                    :order_id, :customer_id, :product_id,
                    :quantity, :unit_price, :total_amount,
                    :order_status, :order_date
                )
            """),
            {
                "order_id": order.order_id,
                "customer_id": order.customer_id,
                "product_id": order.product_id,
                "quantity": order.quantity,
                "unit_price": float(order.unit_price),
                "total_amount": float(total_amount),
                "order_status": order.order_status,
                "order_date": order_date,
            },
        )

        # 2. Save event in outbox
        db.execute(
            text("""
                INSERT INTO order_outbox (
                    event_id, order_id, event_type,
                    payload, status
                )
                VALUES (
                    :event_id, :order_id, :event_type,
                    :payload, 'PENDING'
                )
            """),
            {
                "event_id": event_id,
                "order_id": order.order_id,
                "event_type": "order_created",
                "payload": json.dumps(order_data),
            },
        )

        # 3. Commit both records atomically
        db.commit()

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Order already exists or reference is invalid",
        )

    return {
        **order_data,
        "event_status": "PENDING",
        "message": "Order and outbox event saved successfully",
    }



# GET /orders/{order_id}
@router.get("/{order_id}")
def get_order_by_id(
    order_id: int,
    db: Session = Depends(get_db),
):
    row = db.execute(
        text("""
            SELECT *
            FROM orders
            WHERE order_id = :order_id
        """),
        {"order_id": order_id},
    ).mappings().first()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return dict(row)
