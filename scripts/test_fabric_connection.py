from azure.identity import InteractiveBrowserCredential
from azure.storage.filedatalake import DataLakeServiceClient
from azure.core.exceptions import AzureError

WORKSPACE_ID = "e55692cc-57d2-4fee-b7ca-7bc6e5eb1616"
LAKEHOUSE_ID = "1e0aabde-6ec6-444e-a039-ca8b7892bfdb"

credential = InteractiveBrowserCredential()

service_client = DataLakeServiceClient(
    account_url="https://onelake.dfs.fabric.microsoft.com",
    credential=credential
)

filesystem = service_client.get_file_system_client(
    file_system=WORKSPACE_ID
)

try:
    paths = filesystem.get_paths(
        path=f"{LAKEHOUSE_ID}/Files"
    )

    # Actual OneLake request happens here
    for item in paths:
        print(item.name)

    print("OneLake connection successful!")

except AzureError as error:
    print("OneLake connection failed:")
    print(error)