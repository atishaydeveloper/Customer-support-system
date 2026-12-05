from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from datetime import datetime, timezone
from customer_support.retrieval.search import (
    create_search_client,
    create_embedding_client,
    embed_query,
    semantic_search,
)
from customer_support.schemas.solution_curator import SolutionCuratorOutput

class RetrievalStatus(str, Enum):
    SUCCESS = "success"
    NO_RESULTS = "no_results"


class AssessmentStatus(str, Enum):
    PENDING = "pending"
    RELEVANT = "relevant"
    PARTIALLY_RELEVANT = "partially_relevant"
    IRRELEVANT = "irrelevant"

class ApplicabilityStatus(str, Enum):
    PENDING = "pending"
    APPLICABLE = "applicable"
    PARTIALLY_APPLICABLE = "partially_applicable"
    NOT_APPLICABLE = "not_applicable"
    INSUFFICIENT_CONTEXT = "insufficient_context"

class EvidenceValidationStatus(str, Enum):
    PENDING = "pending"
    VALID = "valid"
    WARNING = "warning"
    INVALID = "invalid"
    INELIGIBLE = "ineligible"

@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    document_title: str

    content: str
    section_path: str
    page_numbers: list[int]
    source_uri: str

    version: str
    effective_date: Optional[str]
    is_active: bool

    rank: int
    search_score: Optional[float] = None
    reranker_score: Optional[float] = None

    relevance: AssessmentStatus = AssessmentStatus.PENDING
    applicability: ApplicabilityStatus = ApplicabilityStatus.PENDING
    assessment_reason: Optional[str] = None
    validation_status: EvidenceValidationStatus = EvidenceValidationStatus.PENDING
    validation_issues: list[str] = field(default_factory=list)

@dataclass
class EvidenceSheet:
    query: str
    retrieval_status: RetrievalStatus
    search_strategy: str

    evidence: list[RetrievedChunk] = field(default_factory=list)

    # Populated during evidence assessment
    knowledge_gaps: list[str] = field(default_factory=list)
    unsupported_procedures: list[str] = field(default_factory=list)
    validation_status: EvidenceValidationStatus = EvidenceValidationStatus.PENDING
    validation_issues: list[str] = field(default_factory=list)

    version_conflicts: list[str] = field(default_factory=list)

    @property
    def has_evidence(self) -> bool:
        return len(self.evidence) > 0

    @property
    def evidence_count(self) -> int:
        return len(self.evidence)

    @property
    def eligible_evidence(self) -> list[RetrievedChunk]:
        return [
            chunk
            for chunk in self.evidence
            if chunk.validation_status in (
                EvidenceValidationStatus.VALID,
                EvidenceValidationStatus.WARNING,
            )
        ]


def build_evidence_sheet(
    query: str,
    search_results,
    search_strategy: str = "semantic",
) -> EvidenceSheet:

    evidence = []

    for rank, result in enumerate(search_results, start=1):

        chunk = RetrievedChunk(
            chunk_id=result["chunk_id"],
            document_id=result["document_id"],
            document_title=result["document_title"],

            content=result["content"],
            section_path=result.get("section_path", ""),
            page_numbers=result.get("page_numbers", []),
            source_uri=result.get("source_uri", ""),

            version=result.get("version", ""),
            effective_date=result.get("effective_date"),
            is_active=result.get("is_active", False),

            rank=rank,
            search_score=result.get("@search.score"),
            reranker_score=result.get("@search.reranker_score"),
        )

        evidence.append(chunk)

    return EvidenceSheet(
        query=query,
        retrieval_status=(
            RetrievalStatus.SUCCESS
            if evidence
            else RetrievalStatus.NO_RESULTS
        ),
        search_strategy=search_strategy,
        evidence=evidence,
    )



def validate_evidence(
    evidence_sheet: EvidenceSheet,
    as_of: Optional[datetime] = None,
) -> EvidenceSheet:

    if as_of is None:
        as_of = datetime.now(timezone.utc)

    if as_of.tzinfo is None:
        raise ValueError("as_of must be timezone-aware.")

    seen_chunk_ids = set()

    for chunk in evidence_sheet.evidence:

        issues=[]
        # 1. Validate essential document information
        required_fields = {
            "chunk_id": chunk.chunk_id,
            "document_id": chunk.document_id,
            "document_title": chunk.document_title,
            "content": chunk.content,
        }

        for field_name, value in required_fields.items():
            if not isinstance(value, str) or not value.strip():
                issues.append(f"Missing or empty {field_name}.")


        # 2. Check duplicate chunks
        if chunk.chunk_id in seen_chunk_ids:
            issues.append("Duplicate chunk retrieved.")

        else:
            seen_chunk_ids.add(chunk.chunk_id)

        # 3. Check document activation
        if not chunk.is_active:
            issues.append("Document is inactive.")

        # 4. Validate effective date
        if chunk.effective_date:

            try:
                effective_date = datetime.fromisoformat(
                    chunk.effective_date.replace("Z", "+00:00")
                )

                if effective_date.tzinfo is None:
                    raise ValueError("Effective date must include timezone.")

                if effective_date > as_of:
                    issues.append("Document is not yet effective.")

            except ValueError:
                issues.append("Invalid effective_date format.")


        else:
            issues.append("Effective date is missing.")


        # 5. Check provenance metadata
        if not chunk.source_uri or not chunk.source_uri.strip():
            issues.append("Source URI is missing.")

        if not chunk.page_numbers:
            issues.append("Page number information is missing.")

        # Determine final validation status
        if any(
            issue.startswith(("Missing or empty", "Invalid effective_date"))
            for issue in issues
        ):
            status = EvidenceValidationStatus.INVALID

        elif any(
            issue in (
                "Duplicate chunk retrieved.",
                "Document is inactive.",
                "Document is not yet effective.",
            )
            for issue in issues
        ):
            status = EvidenceValidationStatus.INELIGIBLE

        elif issues:
            status = EvidenceValidationStatus.WARNING

        else:
            status = EvidenceValidationStatus.VALID

        # 6. Store validation results
        chunk.validation_status = status
        chunk.validation_issues = issues

    # 7. Calculate overall EvidenceSheet status
    statuses = [
        chunk.validation_status
        for chunk in evidence_sheet.evidence
    ]

    if not statuses:
        overall_status = EvidenceValidationStatus.PENDING

    elif EvidenceValidationStatus.INVALID in statuses:
        overall_status = EvidenceValidationStatus.INVALID

    elif EvidenceValidationStatus.INELIGIBLE in statuses:
        overall_status = EvidenceValidationStatus.INELIGIBLE

    elif EvidenceValidationStatus.WARNING in statuses:
        overall_status = EvidenceValidationStatus.WARNING

    else:
        overall_status = EvidenceValidationStatus.VALID

    evidence_sheet.validation_status = overall_status

    evidence_sheet.validation_issues = [
        f"{chunk.chunk_id}: {issue}"
        for chunk in evidence_sheet.evidence
        for issue in chunk.validation_issues
    ]

    return evidence_sheet

def check_document_version_consistency(
    evidence_sheet: EvidenceSheet,
) -> EvidenceSheet:

    documents = {}

    # Group retrieved chunks by document ID
    for chunk in evidence_sheet.eligible_evidence:

        documents.setdefault(chunk.document_id, []).append(chunk)

    conflicts = []

    for document_id, chunks in documents.items():

        # Consider only active versions
        active_chunks = [
            chunk for chunk in chunks
            if chunk.is_active
        ]

        versions = {
            chunk.version.strip()
            for chunk in active_chunks
            if chunk.version and chunk.version.strip()
        }

        # Detect missing version metadata
        missing_versions = [
            chunk.chunk_id
            for chunk in active_chunks
            if not chunk.version or not chunk.version.strip()
        ]

        if missing_versions:
            conflicts.append(
                f"Document '{document_id}' has chunks with missing version metadata: "
                f"{', '.join(missing_versions)}"
            )

        # Detect multiple active versions
        if len(versions) > 1:
            conflicts.append(
                f"Document '{document_id}' has multiple active versions: "
                f"{', '.join(sorted(versions))}"
            )

    evidence_sheet.version_conflicts = conflicts

    return evidence_sheet

def apply_curator_assessment(
    evidence_sheet: EvidenceSheet,
    assessment: SolutionCuratorOutput,
) -> EvidenceSheet:

    eligible_chunks = {
        chunk.chunk_id: chunk
        for chunk in evidence_sheet.eligible_evidence
    }

    assessed_chunks = set()

    for chunk_assessment in assessment.chunk_assessments:

        chunk_id = chunk_assessment.chunk_id

        if chunk_id not in eligible_chunks:
            raise ValueError(
                f"Unknown chunk ID returned by Solution Curator: {chunk_id}"
            )

        if chunk_id in assessed_chunks:
            raise ValueError(
                f"Duplicate chunk assessment returned: {chunk_id}"
            )

        chunk = eligible_chunks[chunk_id]

        chunk.relevance = AssessmentStatus(
            chunk_assessment.relevance.value
        )

        chunk.applicability = ApplicabilityStatus(
            chunk_assessment.applicability.value
        )

        chunk.assessment_reason = chunk_assessment.reason

        assessed_chunks.add(chunk_id)

    missing_chunks = set(eligible_chunks) - assessed_chunks

    if missing_chunks:
        raise ValueError(
            f"Missing assessments for chunks: {sorted(missing_chunks)}"
        )

    evidence_sheet.knowledge_gaps = assessment.knowledge_gaps

    evidence_sheet.unsupported_procedures = (
        assessment.unsupported_procedures
    )

    return evidence_sheet

def retrieve_evidence(
    query: str,
    search_client,
    embedding_client,
    top_k: int = 5,
    company_id: str | None = None,
) -> EvidenceSheet:

    query_embedding = embed_query(
        embedding_client,
        query,
    )

    search_results = semantic_search(
        search_client=search_client,
        query=query,
        query_embedding=query_embedding,
        top_k=top_k,
        company_id=company_id,
    )

    return build_evidence_sheet(
        query=query,
        search_results=search_results,
        search_strategy="semantic_hybrid",
    )


def main(query: str, company_id: str | None = None, index_name: str | None = None) -> EvidenceSheet:

    search_client = create_search_client(index_name=index_name)
    embedding_client = create_embedding_client()

    evidence_sheet = retrieve_evidence(
        query=query,
        search_client=search_client,
        embedding_client=embedding_client,
        top_k=5,
        company_id=company_id,
    )

    evidence_sheet = validate_evidence(evidence_sheet)

    evidence_sheet = check_document_version_consistency(evidence_sheet)

    return evidence_sheet

if __name__ == "__main__":

    search_client = create_search_client()
    embedding_client = create_embedding_client()

    query = "How long does delivery usually take?"

    evidence_sheet = retrieve_evidence(
        query=query,
        search_client=search_client,
        embedding_client=embedding_client,
        top_k=5,
    )

    evidence_sheet = validate_evidence(evidence_sheet)

    evidence_sheet = check_document_version_consistency(evidence_sheet)

    print("\n========== EVIDENCE SHEET ==========")
    print("Query:", evidence_sheet.query)
    print("Status:", evidence_sheet.retrieval_status)
    print("Strategy:", evidence_sheet.search_strategy)
    print("Evidence Count:", evidence_sheet.evidence_count)

    for chunk in evidence_sheet.evidence:
        print("\n------------------------------------")
        print("Chunk ID:", chunk.chunk_id)
        print("Rank:", chunk.rank)
        print("Section:", chunk.section_path)
        print("Pages:", chunk.page_numbers)
        print("Search Score:", chunk.search_score)
        print("Reranker Score:", chunk.reranker_score)
        print("Relevance:", chunk.relevance)
        print("Applicability:", chunk.applicability)
        print("Content:", chunk.content)

    print("\n========== VALIDATION SUMMARY ==========")

    print("Overall Status:", evidence_sheet.validation_status)
    print("Total Retrieved:", evidence_sheet.evidence_count)
    print("Eligible:", len(evidence_sheet.eligible_evidence))

    for chunk in evidence_sheet.evidence:

        print("\n------------------------------------")
        print("Chunk ID:", chunk.chunk_id)
        print("Validation:", chunk.validation_status)
        print("Issues:", chunk.validation_issues)

    print("\n========== DOCUMENT VERSION CHECK ==========")

    if evidence_sheet.version_conflicts:
        print("Version conflicts detected:")

        for conflict in evidence_sheet.version_conflicts:
            print("-", conflict)

    else:
        print("No document version conflicts detected.")
