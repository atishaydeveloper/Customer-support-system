from pydantic import BaseModel, Field


class RetrievalQueryOutput(BaseModel):

    search_query: str = Field(
        min_length=3,
        description=(
            "A focused search query that captures the customer's "
            "issue and the relevant information needed from "
            "the company's knowledge base."
        )
    )