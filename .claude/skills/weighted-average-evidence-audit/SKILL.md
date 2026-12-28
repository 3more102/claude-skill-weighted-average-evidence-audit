---
name: weighted-average-evidence-audit
description: Audit explicitly weighted averages and claimed weighted sums against local JSON with exact rational arithmetic and declared fixed-decimal half-even rounding. Use for grade, survey, engineering report, or portfolio aggregation reconciliation; not for inferring missing weights or validating physical measurements.
---

# Weighted-average evidence audit

1. Ask for the original values, explicitly assigned weights, the claimed weighted sum, weight sum and displayed average, plus the number of decimal places. Preserve exact representations as strings; do not infer missing weights, normalize percentages, or treat unknown values as zero. If any item value/weight is missing, stop and request it.
2. Build a local JSON object following [the local schema](references/schema.md) and examples included with this skill. Items require unique ASCII IDs, positive or zero exact rational weight, and signed rational value. All aggregate claims are optional; their absence requires review.
3. Run `python3 .claude/skills/weighted-average-evidence-audit/scripts/audit.py INPUT.json` from the repository root. Read its structured output; do not suppress a nonzero exit.
4. Explain PASS (all exact aggregate and displayed claims agree), FAIL (one or more mismatches), REVIEW (no mismatches but missing claims), or INVALID (malformed or unsupported input). FAIL takes precedence over REVIEW. Report the expected and presented aggregates. Never call missing or invalid evidence a PASS.
5. The algorithm computes the exact weighted numerator, exact weight denominator, and fixed-place half-even rounded quotient. The weights may be arbitrary nonnegative rationals; the tool never assumes they sum to one or 100. A negative rounded zero is canonicalized as nonnegative zero. Exact aggregate claims may use equivalent fractions or decimals.
6. This is a local read-only arithmetic audit, not a physical measurement, eligibility rule interpretation, grading policy or domain validation. The tool does not write output files, access networks, or alter the evidence; summarize results separately with user permission.
