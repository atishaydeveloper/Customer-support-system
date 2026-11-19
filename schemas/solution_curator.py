from enum import Enum
from pydantic import BaseModel, Field

class RelevanceStatus(str, Enum):
    RELEVANT = "relevant"
    PARTIALLY_RELEVANT = "partially_relevant"
    IRRELEVANT = "irrelevant"

class ApplicabilityStatus(str, Enum):
    APPLICABLE = "applicable"
    PARTIALLY_APPLICABLE = "partially_applicable"
    NOT_APPLICABLE = "not_applicable"
    INSUFFICIENT_CONTEXT = "insufficient_context"

class ChunkAssessment(BaseModel):
    chunk_id: str = Field(
        description="Unique identifier of the retrieved evidence chunk."
    )

    relevance: RelevanceStatus = Field(
        description="How relevant this chunk is to the customer's query."
    )

    applicability: ApplicabilityStatus = Field(
        description="Whether this chunk applies to the customer's specific situation."
    )

    reason: str = Field(
        description="Brief explanation supporting the relevance and applicability assessments."
    )

class SolutionCuratorOutput(BaseModel):

    chunk_assessments: list[ChunkAssessment] = Field(
        description="Relevance and applicability assessments for every retrieved evidence chunk."
    )

    knowledge_gaps: list[str] = Field(
        default_factory=list,
        description="Information required to answer the customer's query that is missing from the available evidence."
    )

    unsupported_procedures: list[str] = Field(
        default_factory=list,
        description="Company procedures or actions that cannot be established or authorized using the available evidence."
    )


if __name__ == "__main__":

    sample = SolutionCuratorOutput(
        chunk_assessments=[
            ChunkAssessment(
                chunk_id="chunk-001",
                relevance="relevant",
                applicability="applicable",
                reason="Directly addresses the customer's question."
            )
        ],
        knowledge_gaps=[],
        unsupported_procedures=[]
    )

    print(sample.model_dump())