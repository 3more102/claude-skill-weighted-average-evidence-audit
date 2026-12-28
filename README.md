# Weighted Average Evidence Audit — Claude Code skill

An offline, dependency-free arithmetic evidence checker. Python 3.9+.
Install by copying the hidden `.claude/skills/weighted-average-evidence-audit` directory into the project; invoke the skill within Claude Code where supported. The helper is independently runnable without Claude Code.

## Input and command

```sh
python3 .claude/skills/weighted-average-evidence-audit/scripts/audit.py .claude/skills/weighted-average-evidence-audit/examples/pass.json
```

See the [self-contained input schema and CLI contract](.claude/skills/weighted-average-evidence-audit/references/schema.md).

- Tests: `python3 -m unittest discover -s .claude/skills/weighted-average-evidence-audit/tests -v`.

No network, no runtime agent invocation, no physical measurements or domain-specific assurance. A passing result means arithmetic consistency only.
