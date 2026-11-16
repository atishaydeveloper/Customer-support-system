from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client

from .datasets.followup_cases import FOLLOWUP_CASES


load_dotenv(
    Path(__file__).resolve().parents[2] / ".env"
)

DATASET_NAME = "crackers-followup-evaluation-v1"

client = Client()

dataset = client.create_dataset(
    dataset_name=DATASET_NAME,
    description=(
        "Evaluation dataset for the Crackers customer "
        "support Follow-up Agent."
    )
)

examples = []

for case in FOLLOWUP_CASES:

    examples.append({
        "inputs": case["inputs"],
        "outputs": case["outputs"],
        "metadata": {
            "case_id": case["id"],
            "description": case["description"]
        }
    })

client.create_examples(
    dataset_id=dataset.id,
    examples=examples
)

print(f"Dataset created: {DATASET_NAME}")
print(f"Total examples: {len(examples)}")