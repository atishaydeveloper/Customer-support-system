import os
from dotenv import load_dotenv

from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import ResourceNotFoundError
from azure.search.documents.indexes import SearchIndexClient

from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    VectorSearch,
    VectorSearchProfile,
    HnswAlgorithmConfiguration,
    HnswParameters,
    SemanticSearch,
    SemanticConfiguration,
    SemanticPrioritizedFields,
    SemanticField,
)

load_dotenv()

SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
ADMIN_KEY = os.getenv("AZURE_SEARCH_ADMIN_KEY")

INDEX_NAME = "crackers-customer-support-v2"

VECTOR_PROFILE_NAME = "crackers-vector-profile"
VECTOR_ALGORITHM_NAME = "crackers-hnsw"

SEMANTIC_CONFIG_NAME = "crackers-semantic-config"

VECTOR_DIMENSIONS = 3072

if not SEARCH_ENDPOINT or not ADMIN_KEY:
    raise ValueError(
        "Missing Azure Search endpoint or admin key. Please set the AZURE_SEARCH_ENDPOINT and AZURE_SEARCH_ADMIN_KEY environment variables."
    )


index_client = SearchIndexClient(
    endpoint=SEARCH_ENDPOINT,
    credential=AzureKeyCredential(ADMIN_KEY),
)


fields = [
    # Unique identifier
    SimpleField(
        name="chunk_id",
        type=SearchFieldDataType.String,
        key=True,
        filterable=True,
        sortable=True,
    ),

    # Document-level metadata
    SimpleField(
        name="company_id",
        type=SearchFieldDataType.String,
        filterable=True,
        facetable=True,
    ),
    SimpleField(
        name="document_id",
        type=SearchFieldDataType.String,
        filterable=True,
    ),
    SearchableField(
        name="document_title",
        type=SearchFieldDataType.String,
    ),
    SimpleField(
        name="source_uri",
        type=SearchFieldDataType.String,
    ),
    SimpleField(
        name="version",
        type=SearchFieldDataType.String,
        filterable=True,
    ),
    SimpleField(
        name="effective_date",
        type=SearchFieldDataType.DateTimeOffset,
        filterable=True,
        sortable=True,
    ),
    SimpleField(
        name="is_active",
        type=SearchFieldDataType.Boolean,
        filterable=True,
    ),

    # Chunk-level metadata
    SimpleField(
        name="chunk_sequence",
        type=SearchFieldDataType.Int32,
        filterable=True,
        sortable=True,
    ),
    SearchableField(
        name="section_path",
        type=SearchFieldDataType.String,
    ),
    SimpleField(
        name="page_numbers",
        type=SearchFieldDataType.Collection(
            SearchFieldDataType.Int32
        ),
    ),

    # Chunk content
    SearchableField(
        name="content",
        type=SearchFieldDataType.String,
    ),

    # Vector representation
    SearchField(
        name="content_vector",
        type=SearchFieldDataType.Collection(
            SearchFieldDataType.Single
        ),
        searchable=True,
        retrievable=False,
        vector_search_dimensions=VECTOR_DIMENSIONS,
        vector_search_profile_name=VECTOR_PROFILE_NAME,
    ),
]


vector_search = VectorSearch(
    algorithms=[
        HnswAlgorithmConfiguration(
            name=VECTOR_ALGORITHM_NAME,
            parameters=HnswParameters(
                m=4,
                ef_construction=400,
                ef_search=500,
                metric="cosine"
            )
        )
    ],
    profiles=[
        VectorSearchProfile(
            name=VECTOR_PROFILE_NAME,
            algorithm_configuration_name=VECTOR_ALGORITHM_NAME,
        )
    ]
)

semantic_search = SemanticSearch(
    configurations=[
        SemanticConfiguration(
            name=SEMANTIC_CONFIG_NAME,
            prioritized_fields=SemanticPrioritizedFields(
                title_field=SemanticField(
                    field_name = "document_title"
                ),
                content_fields=[
                    SemanticField(
                        field_name="content"
                    )
                ]
            )
        )
    ]
)


index = SearchIndex(
    name=INDEX_NAME,
    fields=fields,
    vector_search=vector_search,
    semantic_search=semantic_search,
)

try:
    existing_index = index_client.get_index(INDEX_NAME)
    print(f"Index already exists: {existing_index.name}")
    print("Skipping creation to avoid overwriting its schema.")

except ResourceNotFoundError:
    print("\n========== INDEX SCHEMA DIAGNOSTICS ==========")

    print("Defined fields:")

    for field in index.fields:
        print(
            field.name,
            "| Type:", field.type,
            "| Searchable:", field.searchable,
            "| Retrievable:", field.retrievable
        )

    print("\nSemantic configuration:")

    print(index.semantic_search.as_dict())

    result = index_client.create_index(index)
    print(f"\nIndex created: {result.name}")


created_index = index_client.get_index(INDEX_NAME)
print(f"\nIndex name {created_index.name}")

print("\nFields:")

for field in created_index.fields:
    print(
        f"{field.name:20} "
        f"| Type: {field.type} "
        f"| Key: {field.key} "
        f"| Searchable: {field.searchable} "
        f"| Filterable: {field.filterable}"
    )

print("\nIndex verification completed.")