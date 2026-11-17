from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client

from .datasets.solution_builder_cases import (
    SOLUTION_BUILDER_CASES
)


load_dotenv(
    Path(__file__).resolve().parents[2] / ".env"
)

DATASET_NAME = "crackers-solution-builder-evaluation-v2"


if __name__ == "__main__":

    client = Client()

    dataset = client.create_dataset(
        dataset_name=DATASET_NAME,
        description=(
            "Evaluation dataset for the Crackers "
            "customer support Solution Builder."
        )
    )

    examples = [
        {
            "inputs": case["inputs"],
            "outputs": case["outputs"],
            "metadata": {
                "case_id": case["id"],
                "description": case["description"]
            }
        }
        for case in SOLUTION_BUILDER_CASES
    ]

    client.create_examples(
        dataset_id=dataset.id,
        examples=examples
    )

    print(
        f"Created dataset: {DATASET_NAME}"
    )

    print(
        f"Total examples: {len(examples)}"
    )