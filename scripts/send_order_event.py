
import os
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from azure.eventhub import EventHubProducerClient, EventData
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=True)
connection_string = os.environ.get("EVENTHUB_CONNECTION_STRING")
if not connection_string:
    raise RuntimeError("EVENTHUB_CONNECTION_STRING is not configured")

# Synthetic test order — SQLite data change nahi hoga
order = {
    "event_id": str(uuid4()),
    "event_type": "order_created",
    "order_id": 900001,
    "customer_id": 101,
    "product_id": 25,
    "quantity": 2,
    "unit_price": 15.50,
    "total_amount": 31.00,
    "order_status": "PLACED",
    "order_date": datetime.now(timezone.utc).isoformat()
}

producer = EventHubProducerClient.from_connection_string(
    conn_str=connection_string
)

with producer:
    batch = producer.create_batch()
    batch.add(EventData(json.dumps(order)))
    producer.send_batch(batch)

print("Order event published successfully!")
print("Event ID:", order["event_id"])
