# Input schema and CLI contract

- Root keys: `schema_version` (integer 1), `decimal_places` (integer 0–12), `items` (1–256 objects), `claims` (object).
- Each item has exactly `id`, `value`, `weight`. ID matches ASCII `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`; no duplicates. Value and weight are bounded ASCII rational strings, e.g. `"-1.25"`, `"3/7"`, `"0"`. Integer part and fraction denominator at most 64 digits, decimal fractional part at most 63 digits; no exponent, leading zeros, leading plus, or whitespace. Denominator strictly positive. Weights must be nonnegative with at least one positive.
- Optional claims: `weighted_sum`, `weight_sum` use the same rational syntax but may contain up to 65,536 characters (subject to the total file limit), allowing exact aggregates much larger than individual items; `rounded_average` uses fixed decimal text with exactly the declared places (integer text at zero places), up to 129 integral digits. Canonical display does not use signed zero.
- UTF-8 JSON input max 65,536 bytes; duplicate keys, extra keys, invalid constants, malformed types, non-JSON values and unsupported syntax are rejected. Only reads a regular non-symlink input file; rejects directory and special-file inputs; emits JSON to stdout. Never writes or overwrites evidence.
- PASS exit 0; FAIL exit 1; INVALID exit 2; REVIEW exit 3. Claims omitted do not mean zero; mismatches override missing claims. Missing item weights or values are invalid, not inferred.
- Weighted sum is sum of weight × value; weight sum is sum of weights; average is their quotient, rounded half-to-even at the **explicitly declared** decimal places using exact rational arithmetic.

See `../examples/pass.json`, `../examples/review.json` and `../examples/fail.json`.
