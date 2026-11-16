from langsmith import Client
from .datasets.reasoner_cases import REASONER_CASES
from dotenv import load_dotenv

load_dotenv()

client = Client()

DATASET_NAME = "crackers-reasoner-evaluation-v2"

# Create the dataset
dataset = client.create_dataset(
    dataset_name=DATASET_NAME,
    description=(
        "Regression evaluation dataset for the Crackers customer "
        "support Reasoner. Tests diagnostic accuracy, gap detection, "
        "customer effort, and escalation decisions."
    )
)

# Add examples
for case in REASONER_CASES:

    client.create_example(
        dataset_id=dataset.id,
        inputs=case["inputs"],
        outputs=case["outputs"],
        metadata={
            "case_id": case["id"],
            "description": case["description"]
        }
    )

print(f"Dataset created: {DATASET_NAME}")
print(f"Total examples: {len(REASONER_CASES)}")