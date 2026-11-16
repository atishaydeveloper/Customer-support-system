from langsmith import evaluate

from .evaluators.followup_target import followup_target

from .evaluators.followup_evaluators import (
    action_correctness,
    output_schema_validity,
    message_constraints,
    question_limit,
    decision_priority_correctness
)


DATASET_NAME = "crackers-followup-evaluation-v1"


if __name__ == "__main__":



    results = evaluate(
        followup_target,
        data=DATASET_NAME,
        evaluators=[
            action_correctness,
            output_schema_validity,
            message_constraints,
            decision_priority_correctness
        ],
        experiment_prefix="followup-baseline-v1"
    )

    print("Follow-up evaluation completed.")