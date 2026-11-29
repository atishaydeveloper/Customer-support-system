from pydantic import BaseModel, Field
from typing import Any

class CompanyResponse(BaseModel):
    id: str
    name: str
    domain: str
    support_email: str = Field(alias="supportEmail")
    tagline: str | None = None
    greeting: str | None = None
    index: str

    class Config:
        populate_by_name = True

class CompanyPatchRequest(BaseModel):
    name: str | None = None
    domain: str | None = None
    support_email: str | None = Field(default=None, alias="supportEmail")
    tagline: str | None = None
    greeting: str | None = None
    index: str | None = None

    class Config:
        populate_by_name = True

class CompanyCreateRequest(BaseModel):
    id: str
    name: str
    domain: str | None = None
    support_email: str | None = Field(default=None, alias="supportEmail")
    tagline: str | None = None
    greeting: str | None = None
    index: str | None = "crackers-customer-support-v2"

    class Config:
        populate_by_name = True

class PromptResponse(BaseModel):
    id: str
    name: str
    role: str
    template: str

class PromptPatchRequest(BaseModel):
    template: str

class DocumentResponse(BaseModel):
    id: str
    title: str
    file_name: str = Field(alias="fileName")
    version: str
    effective_date: str = Field(alias="effectiveDate")
    pages: int
    chunks: int
    status: str
    active: bool
    category: str
    error_message: str | None = Field(default=None, alias="errorMessage")

    class Config:
        populate_by_name = True

class ToggleDocumentRequest(BaseModel):
    active: bool
