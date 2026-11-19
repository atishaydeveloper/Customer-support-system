import os

from dotenv import load_dotenv
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from customer_support.ingestion.generate_embeddings import main as generate_embeddings_main

load_dotenv()

AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
AZURE_SEARCH_ADMIN_KEY = os.getenv("AZURE_SEARCH_ADMIN_KEY")

INDEX_NAME = "crackers-customer-support-v2"

UPLOAD_BATCH_SIZE = 16


def create_search_client():

    required_variables = {
        "AZURE_SEARCH_ENDPOINT": AZURE_SEARCH_ENDPOINT,
        "AZURE_SEARCH_ADMIN_KEY": AZURE_SEARCH_ADMIN_KEY,
    }

    missing_variables = [
        key for key, value in required_variables.items()
        if not value
    ]

    if missing_variables:
        raise EnvironmentError(
            f"Missing environment variables: {missing_variables}"
        )

    return SearchClient(
        endpoint=AZURE_SEARCH_ENDPOINT,
        index_name=INDEX_NAME,
        credential=AzureKeyCredential(AZURE_SEARCH_ADMIN_KEY)
    )


def upload_documents(client, documents):

    total_documents = len(documents)

    if not documents:
        print("No documents to upload.")
        return

    successful_uploads = 0
    failed_uploads = []

    for start in range(0, total_documents, UPLOAD_BATCH_SIZE):

        batch = documents[start:start+UPLOAD_BATCH_SIZE]

        results = client.upload_documents(
            documents=batch
        )

        for result in results:
            if result.succeeded:
                successful_uploads += 1
            else:
                failed_uploads.append(
                    {
                        "key":result.key,
                        "status_code": result.status_code,
                        "error": result.error_message,
                    }
                )

        print(
            f"Processed {min(start+len(batch), total_documents)}"
            f"/{total_documents} documents."
        )

    print("\n========== UPLOAD SUMMARY ==========")
    print(f"Total documents: {total_documents}")
    print(f"Successful uploads: {successful_uploads}")
    print(f"Failed uploads: {len(failed_uploads)}")

    if failed_uploads:
        print("\nFailed documents:")

        for failure in failed_uploads:
            print(failure)

        raise RuntimeError(
            f"{len(failed_uploads)} documents failed to upload."
        )


def main():

    print("\nGenerating embeddings...")

    embedded_documents = generate_embeddings_main()

    print("\nInitializing Azure AI Search client...")

    search_client = create_search_client()

    print("\nUploading documents...")

    upload_documents(
        client=search_client,
        documents=embedded_documents,
    )


if __name__ == "__main__":
    main()