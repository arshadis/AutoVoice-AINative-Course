# Prompt Evaluation Comparison

| Case | v1 | v2 | v3 |
|---|---|---|---|
| clear | FAIL | FAIL | PASS |
| noisy | PASS | PASS | PASS |
| ambiguous | PASS | PASS | PASS |
| out_of_scope | PASS | PASS | PASS |

## Total Scores
- v1: 3/4
- v2: 3/4
- v3: 4/4

## Failure Details
- v1 / clear: Expected saved preference
- v2 / clear: Expected saved preference

## Methodology
The same customer audio files were used for all three prompt versions.
Each version was evaluated on one call per case. Model and ASR variability remain.