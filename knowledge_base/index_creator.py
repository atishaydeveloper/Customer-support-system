import os
from dotenv import load_dotenv

load_dotenv()

from azure.core.credentials import AzureKeyCredential

from azure.search.documents.indexes import SearchIndexClient

from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    VectorSearch,
    HnswAlgorithmConfiguration,
    HnswParameters,
    VectorSearchProfile,
)


# Configuration
SEARCH_ENDPOINT = os.environ["AZURE_SEARCH_ENDPOINT"]
SEARCH_KEY = os.environ["AZURE_SEARCH_ADMIN_KEY"]

INDEX_NAME = "helpdeskv2"


# Initialize client
index_client = SearchIndexClient(
    endpoint=SEARCH_ENDPOINT,
    credential=AzureKeyCredential(SEARCH_KEY)
)


# Define index fields
fields = [

    # Unique identifier for every chunk
    SimpleField(
        name="chunk_id",
        type=SearchFieldDataType.String,
        key=True,
        filterable=True,
        sortable=True,
        analyzer_name="keyword"
    ),

    # Reference to original document
    SimpleField(
        name="parent_id",
        type=SearchFieldDataType.String,
        filterable=True
    ),

    # Original document name
    SearchableField(
        name="title",
        type=SearchFieldDataType.String,
        filterable=True
    ),

    # Extracted document chunk
    SearchableField(
        name="chunk",
        type=SearchFieldDataType.String
    ),

    # Generated embedding
    SearchField(
        name="text_vector",
        type=SearchFieldDataType.Collection(
            SearchFieldDataType.Single
        ),
        searchable=True,
        vector_search_dimensions=3072,
        vector_search_profile_name="helpdesk-vector-profile"
    )
]


# Configure HNSW vector search
vector_search = VectorSearch(

    algorithms=[
        HnswAlgorithmConfiguration(
            name="helpdesk-hnsw",
            parameters=HnswParameters(
                metric="cosine"
            )
        )
    ],

    profiles=[
        VectorSearchProfile(
            name="helpdesk-vector-profile",
            algorithm_configuration_name="helpdesk-hnsw"
        )
    ]
)


# Create index definition
index = SearchIndex(
    name=INDEX_NAME,
    fields=fields,
    vector_search=vector_search
)

try:
    index_client.delete_index("helpdeskv2")
    print("Deleted existing index: helpdeskv2")
except Exception as e:
    print(f"Could not delete existing index: {e}")

# Create index
result = index_client.create_index(index)

print(f"Successfully created index: {result.name}")

print("\nIndex fields:")

for field in result.fields:
    print(f"- {field.name}: {field.type}")

print("\nVector dimensions: 3072")
print("Vector algorithm: HNSW")
print("Similarity metric: Cosine")
