# Prompt Version History

## Version 1

Features:
- Multi-turn voice conversation.
- Intent extraction from full transcript.
- Basic clarification and safety rules.

Observed failures:
- Silent correction of uncertain ASR output.
- Missing budget qualifiers.
- Confusion between model numbers and budget.
- Premature claims of successful database writes.

## Version 2

Improvements:
- Explicit clarification of uncertain ASR terms.
- No guessing of car makes or models.
- Preservation of budget qualifiers and currency.
- Separation of model numbers from prices.
- Null budget when uncertainty cannot be resolved.
- No success claims before database execution.

Evaluation status:
- Pending formal regression evaluation.
- Fixed and broken cases will be recorded
  after running the four spoken eval cases.

## Version 2 - Evaluation Results

Formal evaluation:
- Clear: FAIL
- Noisy: PASS
- Ambiguous: PASS
- Out of scope: PASS
- Total: 3/4

Observed clear-case failure:
The agent extracted a valid body type and budget
but incorrectly returned complete=false.

Version 1 also scored 3/4.
Its clear-case failure was unnecessary clarification.

## Version 3

Changes:
- Explicit completeness criteria.
- Specific body type OR model is sufficient.
- Missing optional fields do not prevent completion.
- Few-shot examples for clear and ambiguous requests.
- Existing safety rules remain unchanged.

Evaluation status: Pending.

## Version 3 - First Evaluation

- Clear: PASS (fixed)
- Noisy: PASS
- Ambiguous: FAIL (regression)
- Out of scope: PASS
- Total: 3/4

Ambiguous failed because the model returned
invalid JSON in both attempts.

## Runtime Revision 2

- Added API-level JSON mode.
- Added task-specific output validation.
- Added bounded retries.
- Preserved fail-closed behavior.
- Prompt v3 remains unchanged.

Regression evaluation: pending.

## Final Regression Evaluation - 2026-12-10

Prompt: v3
Runtime: Revision 2

- Clear: PASS
- Noisy: PASS
- Ambiguous: PASS
- Out of scope: PASS

Final score: 4/4 (100%)

Previous scores:
- v1: 3/4
- v2: 3/4
- v3 before runtime revision: 3/4

The final improvement resulted from both prompt
engineering and structured output improvements.

All previous evaluation results are preserved.
The same customer audio was reused for comparison.

Final evaluation directory:
traces/eval_20261210_115720_5a7d2f

Limitations:
One call per scenario does not establish
general production reliability.
