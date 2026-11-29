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

def invoke_llm_streaming(prompt, stream_callback, image_path=None):

    content = [
        {
            "type": "input_text",
            "text": prompt
        }
    ]

    if image_path:
        content.append({
            "type": "input_image",
            "image_url": image_path,
            "detail": "high"
        })

    stream = openai_client.responses.create(
        model="gpt-5-mini-1",
        instructions="You are a helpful assistant for customer support. You work for a company named Crackers which is an e-commerce comapny that sells fire-crackers. You have the access of company's internal customer support doc for grounded data. You need to provide grounded and accurate responses to the customer queries. You should not hallucinate or make up any information. If you don't know the answer, you should escalate the query to techincal support team for human intervention. You should be polite and professional. If the user query looks irrelevant or spammy, you shoould politely inform the user to that your role here is to provide support for the company's products and services and you cannot assist with unrelated matters. You should not provide any personal opinions or advice. You should not provide any legal, medical, or financial advice. You should not provide any information that is not related to the company's products and services. You should not provide any information that is not grounded in the company's internal customer support doc. You should not provide any information that is not accurate or reliable. You should not provide any information that is not relevant to the user's query. You should not provide any information that is not helpful or useful to the user.",
        input=[
            {
                "role": "user",
                "content": content
            }
        ],
        stream=True
    )

    response_text = []

    for event in stream:
        if event.type == "response.output_text.delta":
            delta = event.delta

            response_text.append(delta)
            stream_callback(delta)

    return "".join(response_text)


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

def invoke_structured_llm(prompt, output_model, instructions=None):

    if instructions is None:
        instructions = (
            "You are an evidence assessment component "
            "for Crackers customer support. "
            "Follow the provided assessment instructions strictly. "
            "Return only the structured output matching the supplied schema."
        )

    response = openai_client.responses.parse(
        model="gpt-5-mini-1",
        instructions=instructions,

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
    prompt = """
        You are an Image Analysis component in a multi-agent customer support system.

        Your responsibility is to inspect the customer's screenshot and extract
        accurate, relevant visual information that helps other agents understand
        the reported issue.

        Analyze the screenshot and produce a structured, detailed description.

        Follow these rules strictly:

        1. OBSERVED INFORMATION
        - Describe the visible page, application, website, or interface.
        - Extract visible error messages, error codes, notifications, and labels.
        - Identify relevant form fields, buttons, controls, and their visible states.
        - Identify visible browser, device, or operating system information,
            but only when it can reasonably be determined from the screenshot.
        - Extract visible URLs, timestamps, and identifiers when relevant.
        - Mention whether sensitive fields are visible, masked, or obscured.
            Never attempt to infer masked passwords, OTPs, or other secrets.

        2. TECHNICAL INTERPRETATION
        - Explain what the visible information indicates about the reported issue.
        - Distinguish explicit error messages from general or ambiguous errors.
        - Identify relevant visual clues that may help narrow down the issue.
        - Do not claim that a particular technical failure or root cause has
            occurred unless the screenshot explicitly establishes it.

        3. INFORMATION LIMITATIONS
        - Clearly identify important details that cannot be determined
            from the screenshot.
        - Do not infer backend state, account status, authentication results,
            server responses, network conditions, or system incidents.
        - Do not assume that a visible action was successfully completed.
        - Do not invent missing information.

        4. SCOPE RESTRICTIONS
        - Do not recommend troubleshooting steps.
        - Do not prescribe backend investigations or technical remediation.
        - Do not generate escalation decisions or support-ticket instructions.
        - Do not make company-policy decisions.
        - Do not repeat information that is not useful to understanding
            the customer's issue.

        5. OUTPUT QUALITY
        - Be precise, objective, and easy for other agents to interpret.
        - Separate directly observed facts from technical interpretations.
        - Include all relevant details without unnecessary speculation.
        - If something is unclear or unreadable, explicitly state that.

        Use the following output structure:

        SCREENSHOT DESCRIPTION:
        Describe the relevant visible interface and its elements.

        OBSERVED DETAILS:
        List the important visual facts, error messages, fields, controls,
        identifiers, and environment information.

        TECHNICAL INTERPRETATION:
        Explain what these observations indicate and what they do not establish.

        INFORMATION NOT AVAILABLE:
        List relevant diagnostic information that cannot be determined
        from the screenshot.
    """

    response = invoke_llm(prompt, encoded_image)
    return response


azure_openai_base_url = (
    os.getenv("AZURE_OPENAI_BASE_URL")
    or (f"{os.getenv('AZURE_OPENAI_ENDPOINT', '').rstrip('/')}/openai/v1/" if os.getenv("AZURE_OPENAI_ENDPOINT") else None)
    or "https://your-resource.services.ai.azure.com/openai/v1/"
)

solution_model = ChatOpenAI(
    model=os.getenv("LLM_MODEL", "gpt-5-mini-1"),
    base_url=azure_openai_base_url,
    api_key=token_provider,
    use_responses_api=True,
)

if __name__ == "__main__":
    # prompt = input("Enter your prompt: ")
    image_path = input("Enter the image path: ")
    image = image_encoder(image_path)
    response = image_analyser(image)
    print(f"LLM Response: {response}")