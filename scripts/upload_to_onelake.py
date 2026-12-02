import sys
from pathlib import Path
from io import BytesIO

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from sqlalchemy import text
from azure.identity import InteractiveBrowserCredential
from azure.storage.filedatalake import DataLakeServiceClient

WORKSPACE_ID = "e55692cc-57d2-4fee-b7ca-7bc6e5eb1616"
LAKEHOUSE_ID = "1e0aabde-6ec6-444e-a039-ca8b7892bfdb"

credential = InteractiveBrowserCredential()

service = DataLakeServiceClient(
    account_url="https://onelake.dfs.fabric.microsoft.com",
    credential=credential
)

filesystem = service.get_file_system_client(WORKSPACE_ID)

from app.database.connection import engine

# Read first 100 customers
with engine.connect() as connection:
    customers_df = pd.read_sql(
        text("SELECT * FROM customers ORDER BY customer_id LIMIT 100"),
        connection
    )

# Convert to Parquet in memory
buffer = BytesIO()
buffer.write(customers_df.to_csv(index=False).encode("utf-8"))
buffer.seek(0)

# Upload to Fabric Bronze
file_client = filesystem.get_file_client(
    f"{LAKEHOUSE_ID}/Files/bronze/customers/batch_001.csv"
)
file_client.upload_data(
    buffer.getvalue(),
    overwrite=True
)

print("Uploaded customers:", len(customers_df))
print("Upload to OneLake successful!")

print("Checking uploaded file...")

properties = file_client.get_file_properties()

print("File exists in OneLake!")
print("File size:", properties.size, "bytes")