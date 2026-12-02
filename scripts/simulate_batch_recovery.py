
import sqlite3
import time
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parents[1] / "quickbite.db"

TOTAL_BATCHES = 10
FAIL_BATCH = 6
MAX_RETRIES = 3


def now():
    return datetime.now(timezone.utc).isoformat()


conn = sqlite3.connect(DB_PATH)

# Dedicated simulation checkpoint table
conn.execute("""
CREATE TABLE IF NOT EXISTS ingestion_checkpoints (
    batch_id INTEGER PRIMARY KEY,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    updated_at TEXT NOT NULL
)
""")
conn.commit()


def save_checkpoint(batch_id, status, attempts, error=None):
    conn.execute("""
        INSERT INTO ingestion_checkpoints
            (batch_id, status, attempts, error_message, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(batch_id) DO UPDATE SET
            status = excluded.status,
            attempts = excluded.attempts,
            error_message = excluded.error_message,
            updated_at = excluded.updated_at
    """, (batch_id, status, attempts, error, now()))
    conn.commit()


print("\nStarting batch recovery simulation...\n")

try:
    for batch_id in range(1, TOTAL_BATCHES + 1):

        checkpoint = conn.execute(
            """
            SELECT status, attempts
            FROM ingestion_checkpoints
            WHERE batch_id = ?
            """,
            (batch_id,)
        ).fetchone()

        if checkpoint and checkpoint[0] == "SIMULATED_SUCCESS":
            print(f"Batch {batch_id}: SKIPPED (already successful)")
            continue

        previous_attempts = checkpoint[1] if checkpoint else 0

        for retry in range(1, MAX_RETRIES + 1):
            total_attempts = previous_attempts + retry

            try:
                print(
                    f"Batch {batch_id}: "
                    f"Attempt {retry}/{MAX_RETRIES}"
                )

                # Simulate Batch 6 failing during first script run.
                if batch_id == FAIL_BATCH and previous_attempts == 0:
                    raise ConnectionError(
                        "Simulated OneLake network failure"
                    )

                # No actual upload
                save_checkpoint(
                    batch_id,
                    "SIMULATED_SUCCESS",
                    total_attempts
                )

                print(f"Batch {batch_id}: SUCCESS (simulated)")
                break

            except ConnectionError as error:
                save_checkpoint(
                    batch_id,
                    "FAILED",
                    total_attempts,
                    str(error)
                )

                print(f"Batch {batch_id}: FAILED - {error}")

                if retry < MAX_RETRIES:
                    wait_seconds = 2 ** (retry - 1)
                    print(f"Retrying in {wait_seconds}s...")
                    time.sleep(wait_seconds)
                else:
                    print("Maximum retries reached.")
                    print("Restart script to resume.")
                    raise RuntimeError(
                        f"Batch {batch_id} failed after retries"
                    ) from error

except RuntimeError as error:
    print(error)

finally:
    print("\nCheckpoint Summary:")

    for row in conn.execute("""
        SELECT batch_id, status, attempts
        FROM ingestion_checkpoints
        ORDER BY batch_id
    """):
        print(
            f"Batch {row[0]}: {row[1]} "
            f"| Attempts: {row[2]}"
        )

    conn.close()
