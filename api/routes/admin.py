import logging
import uuid
from typing import Any
from fastapi import (
    APIRouter,
    HTTPException,
    Request,
    UploadFile,
    File,
    Form,
    BackgroundTasks,
    Query,
)
from customer_support.api.schemas.admin import (
    CompanyResponse,
    CompanyPatchRequest,
    CompanyCreateRequest,
    PromptResponse,
    PromptPatchRequest,
    DocumentResponse,
    ToggleDocumentRequest,
)
from customer_support.api.services.company_service import (
    get_all_companies,
    get_company,
    update_company,
    create_company,
)
from customer_support.api.services.metrics_service import (
    get_company_metrics,
    get_company_conversations,
)
from customer_support.api.services.prompt_service import (
    get_company_prompts,
    get_company_prompt,
    update_company_prompt,
    seed_default_prompts_for_company,
)
from customer_support.api.services.knowledge_service import (
    get_company_documents,
    create_document_record,
    update_document_status,
    toggle_document_active,
)
from customer_support.ingestion.pipeline import process_and_ingest_pdf

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
)

# ---------------------------------------------------------------------------
# Companies
# ---------------------------------------------------------------------------
@router.get("/companies", response_model=list[CompanyResponse])
async def list_companies(request: Request):
    pool = request.app.state.db_pool
    return get_all_companies(pool)

@router.post("/companies", response_model=CompanyResponse, status_code=201)
async def post_company(payload: CompanyCreateRequest, request: Request):
    pool = request.app.state.db_pool
    existing = get_company(pool, payload.id)
    if existing:
        raise HTTPException(status_code=409, detail=f"Company with id '{payload.id}' already exists.")
    comp_data = payload.model_dump(by_alias=False, exclude_none=True)
    created = create_company(pool, comp_data)
    # Seed default prompt templates from Crackers for this new company
    try:
        seed_default_prompts_for_company(pool, payload.id)
    except Exception as exc:
        logger.warning("Failed to seed default prompts for company %s: %s", payload.id, exc)
    return created

@router.get("/companies/{company_id}", response_model=CompanyResponse)
async def get_company_detail(company_id: str, request: Request):
    pool = request.app.state.db_pool
    comp = get_company(pool, company_id)
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")
    return comp

@router.patch("/companies/{company_id}", response_model=CompanyResponse)
async def patch_company(company_id: str, payload: CompanyPatchRequest, request: Request):
    pool = request.app.state.db_pool
    comp = update_company(pool, company_id, payload.model_dump(exclude_unset=True))
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")
    return comp

# ---------------------------------------------------------------------------
# Metrics & Conversations
# ---------------------------------------------------------------------------
@router.get("/companies/{company_id}/metrics")
async def get_metrics(company_id: str, request: Request):
    pool = request.app.state.db_pool
    return get_company_metrics(pool, company_id)

@router.get("/companies/{company_id}/conversations")
async def list_conversations(
    company_id: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    pool = request.app.state.db_pool
    return get_company_conversations(pool, company_id, limit, offset)

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------
@router.get("/companies/{company_id}/prompts", response_model=list[PromptResponse])
async def list_prompts(company_id: str, request: Request):
    pool = request.app.state.db_pool
    return get_company_prompts(pool, company_id)

@router.patch("/companies/{company_id}/prompts/{prompt_key}", response_model=PromptResponse)
async def patch_prompt(company_id: str, prompt_key: str, payload: PromptPatchRequest, request: Request):
    pool = request.app.state.db_pool
    res = update_company_prompt(pool, company_id, prompt_key, payload.template)
    if not res:
        raise HTTPException(status_code=404, detail="Prompt not found")
    return res

# ---------------------------------------------------------------------------
# Knowledge Base & Document Ingestion
# ---------------------------------------------------------------------------
@router.get("/companies/{company_id}/knowledge", response_model=list[DocumentResponse])
async def list_knowledge_documents(company_id: str, request: Request):
    pool = request.app.state.db_pool
    return get_company_documents(pool, company_id)

@router.patch("/companies/{company_id}/knowledge/{document_id}")
async def patch_document_active(company_id: str, document_id: str, payload: ToggleDocumentRequest, request: Request):
    pool = request.app.state.db_pool
    res = toggle_document_active(pool, company_id, document_id, payload.active)
    if not res:
        raise HTTPException(status_code=404, detail="Document not found")
    return res

def _run_ingest_job(pool, pdf_bytes: bytes, file_name: str, company_id: str, document_id: str, title: str):
    try:
        result = process_and_ingest_pdf(
            pdf_bytes=pdf_bytes,
            file_name=file_name,
            company_id=company_id,
            document_id=document_id,
            title=title,
        )
        update_document_status(
            pool=pool,
            document_id=document_id,
            status="indexed",
            pages=result["pages"],
            chunks=result["chunks"],
        )
        logger.info("Successfully ingested PDF %s for company %s", file_name, company_id)
    except Exception as exc:
        logger.exception("Failed to ingest PDF %s: %s", file_name, exc)
        update_document_status(
            pool=pool,
            document_id=document_id,
            status="failed",
            error_message=str(exc),
        )

@router.post("/companies/{company_id}/knowledge/upload", response_model=DocumentResponse)
async def upload_knowledge_document(
    company_id: str,
    background_tasks: BackgroundTasks,
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    category: str | None = Form(default="General"),
):
    pool = request.app.state.db_pool
    comp = get_company(pool, company_id)
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    pdf_bytes = await file.read()
    if len(pdf_bytes) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="PDF exceeds 25 MB limit.")

    document_id = f"doc-{uuid.uuid4().hex[:10]}"
    doc_title = title or file.filename.replace(".pdf", "").replace("_", " ").title()

    # Create document record as 'processing'
    record = create_document_record(pool, {
        "id": document_id,
        "company_id": company_id,
        "title": doc_title,
        "file_name": file.filename,
        "version": "1.0",
        "pages": 0,
        "chunks": 0,
        "status": "processing",
        "active": True,
        "category": category or "General",
        "storage_path": None,
    })

    # Schedule background ingestion
    background_tasks.add_task(
        _run_ingest_job,
        pool=pool,
        pdf_bytes=pdf_bytes,
        file_name=file.filename,
        company_id=company_id,
        document_id=document_id,
        title=doc_title,
    )

    return record
