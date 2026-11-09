import os
import sys
from dotenv import load_dotenv

load_dotenv()

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

search_endpoint = os.environ.get("AZURE_SEARCH_ENDPOINT")
search_key = os.environ.get("AZURE_SEARCH_ADMIN_KEY")

search_client = SearchClient(
    endpoint=search_endpoint,
    index_name="rag-1793947651249",
    credential=AzureKeyCredential(search_key)
)

def search_documents(query, top_k=3):
    try:
        results = search_client.search(query, top=top_k)
        return [result for result in results]
    except Exception as e:
        print(f"Error during search: {e}")
        sys.exit(1)


if __name__ == "__main__":
    query = input("Enter your search query: ")
    results = search_documents(query)
    for result in results:
        print(f"\nDocument ID: {result['chunk_id']}")
        print(f"Parent ID: {result['parent_id']}")
        print(f"Title: {result['title']}")
        print(f"Content: {result['chunk']}")
        print("-" * 80)