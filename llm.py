import os
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from azure.ai.projects import AIProjectClient
from langchain_openai import AzureChatOpenAI
from .utils import image_encoder


load_dotenv()

token_provider = get_bearer_token_provider(
    DefaultAzureCredential(),
    "https://ai.azure.com/.default"
)

project_client = AIProjectClient(
    endpoint=os.environ.get("AZURE_PROJECT_ENDPOINT"),
    credential=DefaultAzureCredential()
)

openai_client = project_client.get_openai_client()

def invoke_llm(prompt, image_path=None):

    content = [
        {
            "type":"input_text",
            "text":prompt
        }
    ]
    if image_path:
        content.append({
            "type": "input_image",
            "image_url": image_path,
            "detail":"high"
        })

    response = openai_client.responses.create(
        model="gpt-5-mini-1",
        instructions="You are a helpful assistant for customer support. You work for a company named Crackers which is an e-commerce comapny that sells fire-crackers. You have the access of company's internal customer support doc for grounded data. You need to provide grounded and accurate responses to the customer queries. You should not hallucinate or make up any information. If you don't know the answer, you should escalate the query to techincal support team for human intervention. You should be polite and professional. If the user query looks irrelevant or spammy, you shoould politely inform the user to that your role here is to provide support for the company's products and services and you cannot assist with unrelated matters. You should not provide any personal opinions or advice. You should not provide any legal, medical, or financial advice. You should not provide any information that is not related to the company's products and services. You should not provide any information that is not grounded in the company's internal customer support doc. You should not provide any information that is not accurate or reliable. You should not provide any information that is not relevant to the user's query. You should not provide any information that is not helpful or useful to the user.",
        input= [
            {
                "role": "user",
                "content": content
            }
        ]
    )

    return response.output_text

def invoke_reasoner(prompt, image_path=None):
    content = [
            {
                "type":"input_text",
                "text":prompt
            }
        ]
    if image_path:
        content.append({
            "type": "input_image",
            "image_url": image_path,
            "detail":"high"
        })

    response = openai_client.responses.create(
        model="gpt-5-mini-1",
        instructions="You are a part of a multi agent orchestration where your role is to act and react with the customer query related to the Billing or technical issues. Your task is to generated reasoning based on the user query to add value to the customer support system. You work for Crackers an e-commerce company and your task is to calculate the coverage and understanding of the user query at such extent that no extra information is needed from the user. You need to look whether the issue needs to be escalated to the billing team or technical support team or need more information from the user to fill up the gaps for complete understanding, where True means yes and False means no. You will be provided with the context gathered till now and your task is to generate the output in JSON as per the output schema provided.",
        input=[
            {
                "role": "user",
                "content": content
            }
        ]
    )

    return response.output_text

def invoke_structured_llm(prompt, output_model):

    response = openai_client.responses.parse(
        model="gpt-5-mini-1",

        instructions=(
            "You are an evidence assessment component "
            "for Crackers customer support. "
            "Follow the provided assessment instructions strictly. "
            "Return only the structured output matching the supplied schema."
        ),

        input=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": prompt
                    }
                ]
            }
        ],

        text_format=output_model
    )

    result = response.output_parsed

    if result is None:
        raise ValueError(
            "LLM failed to produce a valid structured response."
        )

    return result

def image_analyser(encoded_image):
    prompt="You have been provided with the customer's screenshot of the issue that they are facing. you are required to generate description and analysis of the image to help the other agents provide this additional necessary context. keep the output detailed and without missing any important detail that is easy to interpret by the agents in the flow. The description should only consist of things that will actually help the agents in derving the conclusion."
    response = invoke_llm(prompt, encoded_image)
    return response

solution_model = ChatOpenAI(
    model="gpt-5-mini-1",
    base_url="https://exploration-170926-resource.services.ai.azure.com/openai/v1/",
    api_key=token_provider,
    use_responses_api=True
)

if __name__ == "__main__":
    # prompt = input("Enter your prompt: ")
    image_path = input("Enter the image path: ")
    image = image_encoder(image_path)
    response = image_analyser(image)
    print(f"LLM Response: {response}")