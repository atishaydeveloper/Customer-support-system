import os
import sys
from dotenv import load_dotenv

load_dotenv()

from azure.core.credentials import AzureKeyCredential
from azure.identity import DefaultAzureCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from azure.ai.inference import EmbeddingsClient
from langchain_core.tools import tool

required_vars = [
    "AZURE_SEARCH_ENDPOINT",
    "AZURE_SEARCH_ADMIN_KEY",
    "AZURE_OPENAI_ENDPOINT",
    "EMBEDDING_KEY",
    "EMBEDDING_DEPLOYMENT"
]

missing_vars = [
    var for var in required_vars
    if not os.environ.get(var)
]

if missing_vars:
    raise EnvironmentError(
        f"Missing environment variables: {', '.join(missing_vars)}"
    )

search_endpoint = os.environ.get("AZURE_SEARCH_ENDPOINT")
search_key = os.environ.get("AZURE_SEARCH_ADMIN_KEY")
azure_endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT")
embedding_key = os.environ.get("EMBEDDING_KEY")

search_client = SearchClient(
    endpoint=search_endpoint,
    index_name="rag-1793947651249",
    credential=AzureKeyCredential(search_key)
)

embedding_client = EmbeddingsClient(
    endpoint=azure_endpoint,
    credential=AzureKeyCredential(embedding_key)
)

def search_chunks(query: str, top_k: int = 5) -> list:

    if top_k < 1:
        raise ValueError("top_k must be greater than 0.")

    if not query.strip():
        raise ValueError("Search query cannot be empty.")

    # Generate query embedding
    response = embedding_client.embed(
        input=[query],
        model=os.environ.get("EMBEDDING_DEPLOYMENT")
    )

    query_vector = response.data[0].embedding

    # Validate embedding dimensions
    if len(query_vector) != 3072:
        raise ValueError(
            f"Expected 3072 dimensions, got {len(query_vector)}"
        )

    # Configure vector search
    vector_query = VectorizedQuery(
        vector=query_vector,
        k_nearest_neighbors=20,
        fields="text_vector",
    )

    # Hybrid search + semantic reranking
    results = search_client.search(
        search_text=query,
        vector_queries=[vector_query],
        select=[
            "chunk_id",
            "parent_id",
            "title",
            "chunk"
        ],
        top=top_k,
        query_type="semantic",
        semantic_configuration_name="default"
    )

    documents = []

    for result in results:

        documents.append({
            "chunk_id": result.get("chunk_id"),
            "parent_id": result.get("parent_id"),
            "title": result.get("title"),
            "chunk": result.get("chunk"),
            "score": result.get("@search.score"),
            "reranker_score": result.get("@search.reranker_score")
        })

    return documents

@tool(response_format="content_and_artifact")
def search_documents(query: str, top_k: int = 3) -> tuple[str, list]:
    """
    Search the customer support knowledge base using hybrid search
    and semantic reranking.

    Args:
        query: Customer's question or issue.
        top_k: Number of relevant document chunks to retrieve.

    Returns:
        Relevant document chunks with source metadata.
    """

    try:
        top_k = max(1, min(top_k, 5))
        documents = search_chunks(query, top_k)

        if not documents:
            return "No relevant documents found.", []

        formatted_documents = []

        for doc in documents:

            formatted_documents.append(
                f"""
                Document: {doc['title']}
                Document ID: {doc['parent_id']}
                Chunk ID: {doc['chunk_id']}
                Relevance Score: {doc['score']}
                Reranker Score: {doc['reranker_score']}

                Content:
                {doc['chunk']}
                """
            )

        content = "\n\n---\n\n".join(formatted_documents)

        return content, documents

    except Exception as e:
        raise


if __name__ == "__main__":

    query = input("Enter your search query: ")

    results = search_chunks(query)

    for result in results:
        print(
            "Document ID:", result.get("chunk_id"),
            "\nTitle:", result.get("title"),
            "\nSearch Score:", result.get("score"),
            "\nReranker Score:", result.get("reranker_score"),
            "\nContent:", result.get("chunk"),
            "\n" + "-" * 80
        )