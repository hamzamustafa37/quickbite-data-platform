
import json
import os
import sqlite3
from pathlib import Path

from dotenv import load_dotenv
from azure.eventhub import EventHubProducerClient, EventData


# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "quickbite.db"

# Load Eventstream connection string
load_dotenv(BASE_DIR / ".env", override=True)

CONNECTION_STRING = os.getenv("EVENTHUB_CONNECTION_STRING")

if not CONNECTION_STRING:
    raise RuntimeError(
        "EVENTHUB_CONNECTION_STRING is missing from .env"
    )


def publish_pending_events():

    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row

    try:
        # 1. Get pending events
        events = conn.execute("""
            SELECT event_id, order_id, payload, retry_count
            FROM order_outbox
            WHERE status = 'PENDING'
              AND retry_count < 5
            ORDER BY created_at, rowid
            LIMIT 100
        """).fetchall()

        print(f"Pending events: {len(events)}")

        if not events:
            print("No pending events to publish.")
            return

        # 2. Connect to Fabric Eventstream
        producer = EventHubProducerClient.from_connection_string(
            conn_str=CONNECTION_STRING
        )

        with producer:
            for event in events:
                try:
                    # 3. Read event payload
                    payload = json.loads(event["payload"])

                    # 4. Publish event
                    batch = producer.create_batch()
                    batch.add(
                        EventData(json.dumps(payload))
                    )
                    producer.send_batch(batch)

                    # 5. Mark event as published
                    conn.execute("""
                        UPDATE order_outbox
                        SET status = 'PUBLISHED',
                            published_at = CURRENT_TIMESTAMP
                        WHERE event_id = ?
                          AND status = 'PENDING'
                    """, (event["event_id"],))

                    conn.commit()

                    print(
                        f"Published order: {event['order_id']}"
                    )

                except Exception as exc:
                    conn.rollback()

                    # 6. Increment retry counter
                    conn.execute("""
                        UPDATE order_outbox
                        SET retry_count = retry_count + 1
                        WHERE event_id = ?
                          AND status = 'PENDING'
                    """, (event["event_id"],))

                    conn.commit()

                    print(
                        f"Failed order {event['order_id']}: "
                        f"{type(exc).__name__}: {exc}"
                    )

    finally:
        conn.close()


if __name__ == "__main__":
    publish_pending_events()
