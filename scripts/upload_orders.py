
import sys
import sqlite3
import hashlib
import time
import random
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from sqlalchemy import text
from azure.identity import InteractiveBrowserCredential
from azure.storage.filedatalake import DataLakeServiceClient
from azure.core.exceptions import (
    AzureError,
    HttpResponseError,
    ResourceNotFoundError,
)

from app.database.connection import engine

WORKSPACE_ID = "e55692cc-57d2-4fee-b7ca-7bc6e5eb1616"
LAKEHOUSE_ID = "1e0aabde-6ec6-444e-a039-ca8b7892bfdb"

BATCH_SIZE = 500
MAX_ATTEMPTS = 3

DB_PATH = Path(__file__).resolve().parents[1] / "quickbite.db"


def now():
    return datetime.now(timezone.utc).isoformat()


def checksum(data):
    return hashlib.sha256(data).hexdigest()


# 1. Create a separate production checkpoint table
checkpoint_db = sqlite3.connect(DB_PATH)

checkpoint_db.execute("""
CREATE TABLE IF NOT EXISTS onelake_order_checkpoints (
    batch_id INTEGER PRIMARY KEY,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    record_count INTEGER NOT NULL,
    checksum TEXT NOT NULL,
    file_path TEXT NOT NULL,
    error_message TEXT,
    updated_at TEXT NOT NULL
)
""")
checkpoint_db.commit()


def save_checkpoint(
    batch_id, status, attempts, record_count,
    file_hash, file_path, error=None
):
    checkpoint_db.execute("""
        INSERT INTO onelake_order_checkpoints
        (batch_id, status, attempts, record_count,
         checksum, file_path, error_message, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(batch_id) DO UPDATE SET
            status = excluded.status,
            attempts = excluded.attempts,
            record_count = excluded.record_count,
            checksum = excluded.checksum,
            file_path = excluded.file_path,
            error_message = excluded.error_message,
            updated_at = excluded.updated_at
    """, (
        batch_id, status, attempts, record_count,
        file_hash, file_path, error, now()
    ))
    checkpoint_db.commit()


# 2. Authenticate with Microsoft Entra ID
credential = InteractiveBrowserCredential()

service = DataLakeServiceClient(
    account_url="https://onelake.dfs.fabric.microsoft.com",
    credential=credential
)

filesystem = service.get_file_system_client(WORKSPACE_ID)


def remote_matches(file_client, expected_hash):
    try:
        remote_data = file_client.download_file().readall()
        return checksum(remote_data) == expected_hash
    except ResourceNotFoundError as error:
        # Missing file is normal; other 404 errors need investigation.
        if "capacity" in str(error).lower():
            raise
        return False


def retryable(error):
    if isinstance(error, HttpResponseError):
        status = error.status_code
        return status is None or status in (408, 429) or status >= 500

    return isinstance(error, (AzureError, OSError))


print("\nStarting reliable OneLake batch ingestion...\n")

uploaded = 0
skipped = 0
failed = 0

try:
    with engine.connect() as connection:
        total = connection.execute(
            text("SELECT COUNT(*) FROM orders")
        ).scalar_one()

        for offset in range(0, total, BATCH_SIZE):
            batch_id = offset // BATCH_SIZE + 1

            # 3. Read one batch using a stable query order
            df = pd.read_sql(
                text("""
                    SELECT * FROM orders
                    ORDER BY rowid
                    LIMIT :limit OFFSET :offset
                """),
                connection,
                params={
                    "limit": BATCH_SIZE,
                    "offset": offset
                }
            )

            if df.empty:
                print(f"Batch {batch_id}: EMPTY")
                continue

            data = df.to_csv(index=False).encode("utf-8")
            file_hash = checksum(data)

            file_path = (
                f"{LAKEHOUSE_ID}/Files/bronze/sqlite/orders/"
                f"batch_{batch_id:03d}.csv"
            )

            file_client = filesystem.get_file_client(file_path)

            checkpoint = checkpoint_db.execute(
                """
                SELECT status, attempts, checksum
                FROM onelake_order_checkpoints
                WHERE batch_id = ?
                """,
                (batch_id,)
            ).fetchone()

            previous_attempts = checkpoint[1] if checkpoint else 0
            success = False

            # 4. Retry up to three times
            for attempt in range(1, MAX_ATTEMPTS + 1):
                total_attempts = previous_attempts + attempt

                try:
                    # Check the actual file even if the checkpoint is missing.
                    if remote_matches(file_client, file_hash):
                        save_checkpoint(
                            batch_id, "SUCCESS", total_attempts - 1,
                            len(df), file_hash, file_path
                        )
                        print(
                            f"Batch {batch_id:03d}: "
                            "SKIPPED - already verified in OneLake"
                        )
                        skipped += 1
                        success = True
                        break

                    print(
                        f"Batch {batch_id:03d}: "
                        f"Upload attempt {attempt}/{MAX_ATTEMPTS}"
                    )

                    # 5. Upload with deterministic filename
                    file_client.upload_data(
                        data,
                        overwrite=True
                    )

                    # 6. Verify actual uploaded content
                    if not remote_matches(file_client, file_hash):
                        raise ValueError(
                            "Uploaded file checksum mismatch"
                        )

                    # 7. Commit checkpoint only after verification
                    save_checkpoint(
                        batch_id, "SUCCESS", total_attempts,
                        len(df), file_hash, file_path
                    )

                    print(
                        f"Batch {batch_id:03d}: SUCCESS "
                        f"({len(df)} orders)"
                    )

                    uploaded += 1
                    success = True
                    break

                except (AzureError, OSError, ValueError) as error:
                    save_checkpoint(
                        batch_id, "FAILED", total_attempts,
                        len(df), file_hash, file_path, str(error)
                    )

                    print(
                        f"Batch {batch_id:03d}: "
                        f"FAILED - {error}"
                    )

                    can_retry = (
                        attempt < MAX_ATTEMPTS
                        and (
                            isinstance(error, ValueError)
                            or retryable(error)
                        )
                    )

                    if not can_retry:
                        break

                    # 8. Exponential backoff with jitter
                    wait = 2 ** (attempt - 1) + random.uniform(0, 0.5)
                    print(f"Retrying in {wait:.1f} seconds...")
                    time.sleep(wait)

            if not success:
                failed += 1
                print(
                    f"Stopping at Batch {batch_id}. "
                    "Rerun the script after fixing the issue."
                )
                break

    print("\nIngestion Summary")
    print("Total source orders:", total)
    print("New batches uploaded:", uploaded)
    print("Already uploaded batches:", skipped)
    print("Failed batches:", failed)

finally:
    checkpoint_db.close()

    close_credential = getattr(credential, "close", None)
    if callable(close_credential):
        close_credential()
