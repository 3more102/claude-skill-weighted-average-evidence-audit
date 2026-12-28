# Offline validation

- All 9 standard-library unittest methods passed on the recorded Python runtime.
- 600 deterministic random rational datasets compared to an independent common-denominator integer arithmetic oracle, with all three aggregate checks compared to exact expected outputs, one omitted claim and one wrong claim per field per dataset (3,600 negative/review controls).
- Positive, negative and zero rounding ties, equivalent aggregate fractions and decimal representations, dominance of FAIL over REVIEW, stable repeated CLI output, input preservation, malformed JSON/schema/type/syntax limits, nonregular input rejection, support for >64-digit exact aggregate claims, and >4,300-digit expected intermediates.
- Input files were verified byte-identical across CLI runs, and no new files were created in their directories.
- This is offline Python validation only. The actual Claude Code runtime was not invoked. No clinical/physical/domain measurement validation or network/publishing was performed.
