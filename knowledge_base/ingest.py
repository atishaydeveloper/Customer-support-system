import os
import time
from dotenv import load_dotenv

from azure.storage.blob import BlobServiceClient
from azure.search.documents.indexes import SearchIndexerClient
from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import ResourceNotFoundError

load_dotenv()

connection_string = os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
search_endpoint = os.environ.get("AZURE_SEARCH_ENDPOINT")
search_admin_key = os.environ.get("AZURE_SEARCH_ADMIN_KEY")

container_name = os.environ.get("AZURE_STORAGE_CONTAINER")
indexer_name = os.environ.get("AZURE_SEARCH_INDEXER")

blob_service = BlobServiceClient.from_connection_string(connection_string)

search_client = SearchIndexerClient(
    endpoint=search_endpoint,
    credential=AzureKeyCredential(search_admin_key)
)

def upload_document(file_path):
    file_name = os.path.basename(file_path)

    container = blob_service.get_container_client(container_name)

    blob = container.get_blob_client(file_name)

    with open(file_path, "rb") as data:
        blob.upload_blob(data, overwrite=True)

    print(f"Uploaded {file_name} to Azure Blob Storage.")


def trigger_indexer():
    try:
        search_client.run_indexer(indexer_name)
        print(f"Triggered indexer: {indexer_name}")
    except ResourceNotFoundError:
        print(f"Indexer {indexer_name} not found. Please check the indexer name and try again.")



def monitor_indexer():

    while True:
        status = search_client.get_indexer_status(indexer_name)

        execution = status.last_result

        if not execution:
            print("No execution result available.")
            time.sleep(10)
            continue

        print("\n========== INDEXER DIAGNOSTICS ==========")

        print("Status:", execution.status)
        print("Error message:", execution.error_message)
        print("Items processed:", execution.item_count)
        print("Failed items:", execution.failed_item_count)

        if execution.errors:
            print("\n--- ERRORS ---")

            for error in execution.errors:
                print("Key:", error.key)
                print("Name:", error.name)
                print("Message:", error.message)
                print("Details:", error.details)

        if execution.warnings:
            print("\n--- WARNINGS ---")

            for warning in execution.warnings:
                print("Message:", warning.message)

        print("=========================================\n")

        status_value = str(execution.status).lower()

        if status_value in [
            "success",
            "transientfailure",
            "persistentfailure"
        ]:
            break

        time.sleep(10)


def ingest_document(file_path):
    upload_document(file_path)
    trigger_indexer()
    monitor_indexer()


if __name__ == "__main__":
    # Example usage
    file_path = "E:/Ashu_Main/kartavya/the_post_design_architecture/deep_dive/customer_support/knowledge_base/data/customersupport.pdf"  # Replace with your document path
    ingest_document(file_path)