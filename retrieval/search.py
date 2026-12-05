import os
import math

from dotenv import load_dotenv
from azure.core.credentials import AzureKeyCredential
from azure.ai.inference import EmbeddingsClient
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery

load_dotenv()

AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
AZURE_SEARCH_ADMIN_KEY = os.getenv("AZURE_SEARCH_ADMIN_KEY")

INDEX_NAME = "crackers-customer-support-v2"

AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
EMBEDDING_KEY = os.environ.get("EMBEDDING_KEY")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_DEPLOYMENT")

VECTOR_DIMENSIONS = 3072

VECTOR_FIELD = "content_vector"
VECTOR_K = 50
TOP_K = 10


def _escape_odata_string(value: str) -> str:
    """Escape single quotes for Azure AI Search OData string literals."""
    return value.replace("'", "''")


def create_search_client(index_name: str | None = None):

    required_variables = {
        "AZURE_SEARCH_ENDPOINT": AZURE_SEARCH_ENDPOINT,
        "AZURE_SEARCH_ADMIN_KEY": AZURE_SEARCH_ADMIN_KEY,
    }

    missing_variables = [
        key for key, value in required_variables.items() if not value
    ]

    if missing_variables:
        raise EnvironmentError(
            f"Missing environment variables: {missing_variables}"
        )

    return SearchClient(
        endpoint=AZURE_SEARCH_ENDPOINT,
        index_name=index_name or INDEX_NAME,
        credential=AzureKeyCredential(AZURE_SEARCH_ADMIN_KEY),
    )

def create_embedding_client():
    required_variables = {
        "AZURE_OPENAI_ENDPOINT": AZURE_OPENAI_ENDPOINT,
        "EMBEDDING_KEY": EMBEDDING_KEY,
        "EMBEDDING_DEPLOYMENT": EMBEDDING_MODEL,
    }

    missing_variables = [
        key for key, value in required_variables.items() if not value
    ]

    if missing_variables:
        raise EnvironmentError(
            f"Missing environment variables: {missing_variables}"
        )

    return EmbeddingsClient(
        endpoint=AZURE_OPENAI_ENDPOINT,
        credential=AzureKeyCredential(EMBEDDING_KEY),
    )


def embed_query(client: EmbeddingsClient, query: str) -> list[float]:

    if not query or not query.strip():
        raise ValueError("Query cannot be empty.")

    response = client.embed(
        input=[query.strip()],
        model=EMBEDDING_MODEL,
    )

    embeddings = sorted(
        response.data,
        key=lambda item: item.index,
    )

    if len(embeddings) != 1:
        raise ValueError(
            f"Expected 1 embedding, recieved {len(embeddings)}."
        )

    embedding = embeddings[0].embedding

    if len(embedding) != VECTOR_DIMENSIONS:
        raise ValueError(
            f"Expected {VECTOR_DIMENSIONS} dimensions, "
            f"received {len(embedding)}"
        )

    if not all(math.isfinite(value) for value in embedding):
        raise ValueError("Embedding contains invalid numeric values.")

    return embedding

def vector_search(
    search_client: SearchClient,
    query_embedding: list[float],
    top_k: int = TOP_K,
    company_id: str | None = None,
):
    vector_query = VectorizedQuery(
        vector=query_embedding,
        k_nearest_neighbors=VECTOR_K,
        fields=VECTOR_FIELD,
    )

    search_filter = "is_active eq true"
    if company_id:
        search_filter += f" and company_id eq '{_escape_odata_string(company_id)}'"

    results = search_client.search(
        search_text=None,
        vector_queries=[vector_query],
        filter=search_filter,
        select=[
            "chunk_id",
            "document_id",
            "document_title",
            "version",
            "section_path",
            "page_numbers",
            "content",
        ],
        top=top_k,
    )

    return list(results)

def hybrid_search(
    search_client: SearchClient,
    query: str,
    query_embedding: list[float],
    top_k: int = TOP_K,
    company_id: str | None = None,
):

    vector_query = VectorizedQuery(
        vector=query_embedding,
        k_nearest_neighbors=VECTOR_K,
        fields=VECTOR_FIELD,
    )

    search_filter = "is_active eq true"
    if company_id:
        search_filter += f" and company_id eq '{_escape_odata_string(company_id)}'"

    results = search_client.search(
        search_text=query,
        vector_queries=[vector_query],
        filter=search_filter,
        select=[
            "chunk_id",
            "document_id",
            "document_title",
            "version",
            "section_path",
            "page_numbers",
            "content",
        ],
        top=top_k,
    )

    return list(results)

def semantic_search(search_client, query, query_embedding, top_k=TOP_K, company_id: str | None = None):

    vector_query = VectorizedQuery(
        vector=query_embedding,
        k_nearest_neighbors=VECTOR_K,
        fields=VECTOR_FIELD,
    )

    search_filter = "is_active eq true"
    if company_id:
        search_filter += f" and company_id eq '{_escape_odata_string(company_id)}'"

    results = search_client.search(
        search_text=query,
        vector_queries=[vector_query],
        query_type="semantic",
        semantic_configuration_name="crackers-semantic-config",
        filter=search_filter,
        select=[
            "chunk_id",
            "document_id",
            "document_title",
            "content",
            "section_path",
            "page_numbers",
            "source_uri",
            "version",
            "effective_date",
            "is_active",
            "chunk_sequence",
        ],
        top=top_k,
    )

    return list(results)

def display_search_results(results, search_type="SEARCH"):

    print(f"\n========== {search_type.upper()} RESULTS ==========")

    if not results:
        print("No matching documents found.")
        return

    for rank, result in enumerate(results, start=1):

        print(f"\nResult #{rank}")
        print(f"Chunk ID: {result['chunk_id']}")
        print(f"Section: {result['section_path']}")
        print(f"Pages: {result['page_numbers']}")
        print(f"Search Score: {result.get('@search.score')}")
        print(f"Content:\n{result['content']}")
        print("-" * 80)

def main():

    print("Initializing Azure clients...")

    search_client = create_search_client()
    embedding_client = create_embedding_client()

    query = "How long does delivery usually take?"

    print(f"\nCustomer Query: {query}")

    query_embedding = embed_query(
        client=embedding_client,
        query=query,
    )

    print(f"Query embedding dimensions: {len(query_embedding)}")

    # Vector Search
    vector_results = vector_search(
        search_client=search_client,
        query_embedding=query_embedding,
        top_k=TOP_K,
    )

    # Hybrid Search
    hybrid_results = hybrid_search(
        search_client=search_client,
        query=query,
        query_embedding=query_embedding,
        top_k=TOP_K,
    )

    print("\n\n========== VECTOR SEARCH ==========")
    display_search_results(vector_results, "VECTOR SEARCH")

    print("\n\n========== HYBRID SEARCH ==========")
    display_search_results(hybrid_results, "HYBRID SEARCH")

EVALUATION_QUERIES = [
    "How long does delivery usually take?",
    "What is your free shipping policy?",
    "I paid but haven't received my order confirmation.",
    "How long will my refund take?",
    "My OTP is not arriving.",
    "Can I cancel an order that has already been shipped?",
]

def search_docs(query, company_id: str | None = None, index_name: str | None = None):
    search_client = create_search_client(index_name=index_name)
    embedding_client = create_embedding_client()

    query_embedding = embed_query(
        embedding_client,
        query
    )

    semantic_res = semantic_search(
        search_client,
        query,
        query_embedding,
        top_k=5,
        company_id=company_id,
    )

    return semantic_res

def evaluate_retrieval(search_client, embedding_client):

    for index, query in enumerate(EVALUATION_QUERIES, start=1):

        print("\n" + "=" * 80)
        print(f"QUERY {index}: {query}")
        print("=" * 80)

        query_embedding = embed_query(
            embedding_client,
            query
        )

        vector_results = vector_search(
            search_client,
            query_embedding,
            top_k=5
        )

        hybrid_results = hybrid_search(
            search_client,
            query,
            query_embedding,
            top_k=5
        )

        semantic_results = semantic_search(
            search_client,
            query,
            query_embedding,
            top_k=5
        )

        print("\n---------- VECTOR SEARCH ----------")

        for rank, result in enumerate(vector_results, start=1):
            print(
                f"{rank}. {result['chunk_id']} | "
                f"Score: {result.get('@search.score')} | "
                f"Section: {result.get('section_path')}"
            )

        print("\n---------- HYBRID SEARCH ----------")

        for rank, result in enumerate(hybrid_results, start=1):
            print(
                f"{rank}. {result['chunk_id']} | "
                f"Score: {result.get('@search.score')} | "
                f"Section: {result.get('section_path')}"
            )

        print("\n---------- SEMANTIC SEARCH ----------")

        for rank, result in enumerate(semantic_results, start=1):
            print(f"\n{rank}. {result['chunk_id']}")
            print(f"Reranker Score: {result.get('@search.reranker_score')}")
            print(f"Section: {result.get('section_path')}")
            print(f"Content: {result.get('content')}")
            print("-" * 80)

if __name__ == "__main__":
    search_client = create_search_client()
    embedding_client = create_embedding_client()

    evaluate_retrieval(
        search_client,
        embedding_client
    )