import os
import math

from dotenv import load_dotenv
from azure.ai.inference import EmbeddingsClient
from azure.core.credentials import AzureKeyCredential
from customer_support.ingestion.chunk_text import load_and_chunk_document

load_dotenv()

azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
embedding_key = os.environ.get("EMBEDDING_KEY")
embedding_model = os.environ.get("EMBEDDING_DEPLOYMENT")

VECTOR_DIMENSIONS = 3072

def create_embedding_client():
    required_variables = {
        "AZURE_OPENAI_ENDPOINT": azure_endpoint,
        "EMBEDDING_KEY": embedding_key,
        "EMBEDDING_DEPLOYMENT": embedding_model
    }

    missing_variables = [
        key for key, value in required_variables.items()
        if not value
    ]

    if missing_variables:
        raise EnvironmentError(
            f"Missing environment variables: {missing_variables}"
        )

    return EmbeddingsClient(
        endpoint=azure_endpoint,
        credential=AzureKeyCredential(embedding_key)
    )


def generate_test_embedding():
    client = create_embedding_client()

    test_text = (
        "Customers can return eligible products "
        "within seven calender days of delivery."
    )

    response = client.embed(
        input=[test_text],
        model=embedding_model
    )

    embedding = response.data[0].embedding

    print("\n========== EMBEDDING DIAGNOSTICS ==========")

    print(f"Model: {embedding_model}")
    print(f"Embedding dimensions: {len(embedding)}")
    print(f"Expected dimensions: {VECTOR_DIMENSIONS}")

    if len(embedding) != VECTOR_DIMENSIONS:
        raise ValueError(
            f"Expected {VECTOR_DIMENSIONS} dimensions, "
            f"received {len(embedding)}"
        )

    if not all(math.isfinite(value) for value in embedding):
        raise ValueError("Embedding contains invalid numeric values.")

    print("Embedding generation successful.")
    print("Embedding validation successful.")

    return embedding


BATCH_SIZE = 16

def generate_embeddings(client, texts):
    """
    Generate embeddings for a batch of texts.
    """

    if not texts:
        return []


    response = client.embed(
        input=texts,
        model=embedding_model
    )

    sorted_embeddings = sorted(
        response.data,
        key=lambda item: item.index
    )

    return [
        item.embedding
        for item in sorted_embeddings
    ]


def validate_embeddings(embeddings:list[list[float]]):

    for index, embedding in enumerate(embeddings):

        if len(embedding) != VECTOR_DIMENSIONS:
            raise ValueError(
                f"Embedding {index} has {len(embedding)} dimensions."
                f"Expected {VECTOR_DIMENSIONS} dimensions."
            )

        if not all(math.isfinite(value) for value in embedding):
            raise ValueError(
                f"Embedding {index} contains invalid numeric values."
            )

def embed_documents(documents, client):

    embedded_documents = []
    total_documents = len(documents)

    print("\n========== BATCH EMBEDDING ==========")
    print(f"Total documents: {total_documents}")
    print(f"Batch Size: {BATCH_SIZE}")

    for start in range(0, total_documents, BATCH_SIZE):

        batch = documents[start:start+BATCH_SIZE]

        texts = [
            document.page_content
            for document in batch
        ]

        embeddings = generate_embeddings(client, texts)

        if len(embeddings) != len(batch):
            raise ValueError(
                "Number of embeddings does not match number of documents."
            )

        validate_embeddings(embeddings)

        for document, embedding in zip(batch, embeddings):

            record = {
                "chunk_id": document.metadata["chunk_id"],
                "document_id": document.metadata["document_id"],
                "document_title": document.metadata["document_title"],
                "source_uri": document.metadata["source_uri"],
                "version": document.metadata["version"],
                "effective_date": document.metadata["effective_date"],
                "is_active": document.metadata["is_active"],
                "chunk_sequence": document.metadata["chunk_sequence"],
                "section_path": document.metadata["section_path"],
                "page_numbers": document.metadata["page_numbers"],
                "content": document.page_content,
                "content_vector": embedding,
            }

            embedded_documents.append(record)

        processed = min(start + BATCH_SIZE, total_documents)

        print(f"Processed {processed}/{total_documents}")

    print("\n========== EMBEDDING SUMMARY ==========")
    print(f"Total embedded documents: {len(embedded_documents)}")
    print(f"Vector dimensions: {VECTOR_DIMENSIONS}")

    return embedded_documents

def main():
    # 1. Generate chunks
    documents = load_and_chunk_document()

    # 2. Initialize embedding client
    client = create_embedding_client()

    # 3. Generate embeddings
    embedded_documents = embed_documents(documents, client)

    # 4. Final validation
    assert len(embedded_documents) == len(documents)

    chunk_ids = [
        document["chunk_id"]
        for document in embedded_documents
    ]

    assert len(chunk_ids) == len(set(chunk_ids)), (
        "Duplicate chunk IDs found."
    )

    print("\nEmbedding pipeline completed successfully.")

    return embedded_documents


if __name__ == "__main__":
    main()