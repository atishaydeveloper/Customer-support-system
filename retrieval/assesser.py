import os
from dotenv import load_dotenv

from azure.ai.projects import AIProjectClient
from azure.core.credentials import AzureKeyCredential
from customer_support.llm import invoke_llm


load_dotenv()

def assess_evidence(evidence_sheet:dict) -> dict:
    prompt = """
        You are an expert in deriving relevance and applicabilty of an evidence with the users actual query.
        You are provide with the evidence sheet, the users actual query and the context .
    """
