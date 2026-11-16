from langsmith import evaluate

from .evaluators.reasoner_target import reasoner_target
from .evaluators.reasoner_evaluators import (
    escalation_correctness,
    resolution_status_correctness,
    output_schema_validity,
    diagnostic_behavior_correctness
)

DATASET_NAME = "crackers-reasoner-evaluation-v2"

results = evaluate(
    reasoner_target,
    data=DATASET_NAME,
    evaluators=[
        escalation_correctness,
        resolution_status_correctness,
        output_schema_validity,
        diagnostic_behavior_correctness
    ],
    experiment_prefix="reasoner-evaluation-v2"
)

print(results)