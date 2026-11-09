import os
from dotenv import load_dotenv
from typing import Annotated, List, Dict, Any, TypedDict
import re

from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage
from llm import invoke_llm
from mail import send_email
from utils import verify_email, verify_name
from knowledge_base.rag import search_documents

load_dotenv()

class State(TypedDict):
    name: str
    email: str
    messages: Annotated[list, add_messages]
    intent: str
    reasoning: str


def get_customer_info(state: State) -> dict:
    if state["name"] and state["email"]:
        query = input("Please enter your query: ")
        while len(query.strip()) == 0:
            print("Query cannot be empty. Please enter your query.")
            query = input("Please enter your query: ")
        while len(query) > 500:
            print("Query is too long. Please enter a query with less than 500 characters.")
            query = input("Please enter your query: ")
        return {"messages": [HumanMessage(content=query)]}

    else:
        name = input("Please enter your name: ")
        while not verify_name(name):
            print("Invalid name. Please enter a valid name (only alphabetic characters).")
            name = input("Please enter your name: ")
        email = input("Please enter your email: ")
        while not verify_email(email):
            print("Invalid email address. Please enter a valid email address.")
            email = input("Please enter your email: ")
        query = input("Please enter your query: ")
        while len(query.strip()) == 0:
            print("Query cannot be empty. Please enter your query.")
            query = input("Please enter your query: ")
        while len(query) > 500:
            print("Query is too long. Please enter a query with less than 500 characters.")
            query = input("Please enter your query: ")

        return {"name": name, "email": email, "messages": [HumanMessage(content=query)]}

def intent_definition():
    return {
        "Billing": "Queries related to billing, payments, invoices, refunds, or any financial transactions.",
        "Technical Support": "Queries related to technical issues, product malfunctions, troubleshooting, or any technical assistance.",
        "General Inquiry": "Queries that are general in nature, not specifically related to billing or technical support. This can include questions about products, services, policies, or other general information."
    }

def intent_classifier(state: State) -> dict:
    prompt = f"Classify the intent of the following customer query:\n{state['messages'][-1].content}\n\nPossible intents: Billing, Technical Support, General Inquiry. Output only the intent name and the reasoning behind the classification. the output schema should be in the following format: {{'intent': 'Intent Name', 'reasoning': 'Reasoning behind the classification'}}"
    response = invoke_llm(prompt)
    # print(f"LLM Response: {response}")
    response = eval(response)  # Convert string representation of dict to actual dict
    intent = response["intent"]
    reasoning = [AIMessage(content=response["reasoning"])]  # Wrap reasoning in AIMessage for consistency
    return {"intent": intent, "reasoning": reasoning}

def router(state: State) -> dict:
    intent = state["intent"]
    if intent == "General Inquiry":
        return "general_inquiry_handler"
    elif intent == "Billing":
        return "billing_handler"
    elif intent == "Technical Support":
        return "technical_support_handler"
    else:
        return {"messages": [AIMessage(content="I'm sorry, I cannot handle this type of query at the moment.")]}

def general_inquiry_handler(state: State) -> dict:
    print("Handling general inquiry...")
    retrieve_context = search_documents(state['messages'][-1].content)
    prompt = f"Customer Name: {state['name']}\nCustomer Query: {state['messages'][-1].content}\nContext: {retrieve_context}\n\nPlease provide a response to the customer's general inquiry. Use the context provided to ensure the response is accurate and grounded in the company's internal customer support documentation. The response should be polite, professional, and helpful. If the query is irrelevant or spammy, politely inform the user that your role is to provide support for the company's products and services and you cannot assist with unrelated matters. Use the retrieved context when its relevant to the user's query. If the context is not relevant, do not use it in your response."
    response = invoke_llm(prompt)
    return {"messages": [AIMessage(content=response)]}

def billing_handler(state: State) -> dict:
    print("Handling billing query...")
    prompt = f"Customer Name: {state['name']}\nCustomer Email: {state['email']}\nCustomer Query: {state['messages'][-1].content}\n\nThe customer has a {state['intent']} query. Please provide a response to the customer's billing query in an email format that will be sent to the user's email address: {state['email']}. Specifiy the subject of the email and the body of the email. The output schema should be in the following format: {{'subject': 'Email Subject', 'body': 'Email Body'}}. Address the customer by their name in the email body. The email should specify that a person from the billing team will reach out to them shortly. The email should be polite and professional."
    response = invoke_llm(prompt)
    response = eval(response)  # Convert string representation of dict to actual dict
    send_email(to_email=state['email'], subject=response['subject'], body=response['body'])
    return {"messages": [AIMessage(content="Email sent successfully!")]}

def technical_support_handler(state: State) -> dict:
    print("Handling technical support query...")
    prompt = f"Customer Name: {state['name']}\nCustomer Email: {state['email']}\nCustomer Query: {state['messages'][-1].content}\n\nThe customer has a {state['intent']} query. Please provide a response to the customer's technical support query in an email format that will be sent to the user's email address: {state['email']}. Specifiy the subject of the email and the body of the email. The output schema should be in the following format: {{'subject': 'Email Subject', 'body': 'Email Body'}}. Address the customer by their name in the email body. The email should specify that a person from the technical support team will reach out to them shortly. The email should be polite and professional."
    response = invoke_llm(prompt)
    response = eval(response)  # Convert string representation of dict to actual dict
    send_email(to_email=state['email'], subject=response['subject'], body=response['body'])
    return {"messages": [AIMessage(content="Email sent successfully!")]}

def output_state(state: State) -> dict:
    print(f"Customer Name: {state['name']}")
    print(f"Customer Email: {state['email']}")
    print(f"Customer Query: {state['messages'][-1].content}")
    print(f"Classified Intent: {state['intent']}")
    print(f"Reasoning: {state['reasoning']}")

    return {}

builder = StateGraph(State)
builder.add_node("get_customer_info", get_customer_info)
builder.add_node("intent_classifier", intent_classifier)
builder.add_node("general_inquiry_handler", general_inquiry_handler)
builder.add_node("billing_handler", billing_handler)
builder.add_node("technical_support_handler", technical_support_handler)

builder.add_edge(START, "get_customer_info")
builder.add_edge("get_customer_info", "intent_classifier")
builder.add_conditional_edges(
    "intent_classifier",
    router,
    {
        "general_inquiry_handler": "general_inquiry_handler",
        "billing_handler": "billing_handler",
        "technical_support_handler": "technical_support_handler",
    }
)
builder.add_edge("billing_handler", "get_customer_info")
builder.add_edge("technical_support_handler", "get_customer_info")
builder.add_edge("general_inquiry_handler", "get_customer_info")

graph = builder.compile()

if __name__ == "__main__":
    result = graph.invoke({})
    print(f"Final Result: {result['messages'][-1].content}")