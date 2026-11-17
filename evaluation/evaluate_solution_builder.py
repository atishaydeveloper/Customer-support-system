from langsmith import evaluate

from .evaluators.solution_builder_target import (
    solution_builder_target
)

from .evaluators.solution_builder_evaluators import (
    output_schema_validity,
    retrieval_execution,
    retrieval_artifact_validity,
    operational_boundary_compliance,
    sensitive_information_safety
)


DATASET_NAME = "crackers-solution-builder-evaluation-v2"


if __name__ == "__main__":

    results = evaluate(
        solution_builder_target,
        data=DATASET_NAME,

        evaluators=[
            output_schema_validity,
            retrieval_execution,
            retrieval_artifact_validity,
            operational_boundary_compliance,
            sensitive_information_safety
        ],

        experiment_prefix="solution-builder-baseline-v2"
    )

    print(
        "Solution Builder evaluation completed."
    )