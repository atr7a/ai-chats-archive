# Security audit — legacy Gitleaks findings

## Scope
A full reachable-Git-history scan using Gitleaks v8.24.2 on commit `9cc3df7` reported five findings under the `generic-api-key` rule. The scan did not expose secret values in this report.

| Legacy path | Finding type | Count | New ETL treatment |
|---|---|---:|---|
| `site/data/archive/chunks/claude/programming/part-0001.json` | generic-api-key | 1 | Legacy chunk excluded from the new build input; matching high-entropy credential-like values are rejected/redacted by canonical ETL tests. |
| `site/data/archive/chunks/chatgpt/programming/part-0001.json` | generic-api-key | 1 | Legacy chunk excluded from the new build input; matching high-entropy credential-like values are rejected/redacted by canonical ETL tests. |
| `site/data/archive/chunks/chatgpt/design-frontend/part-0002.json` | generic-api-key | 3 | Legacy chunk excluded from the new build input; matching high-entropy credential-like values are rejected/redacted by canonical ETL tests. |
| **Total** | **generic-api-key** | **5** | **No Git history rewrite performed.** |

## Handling decision
- Do not rewrite Git history in this phase.
- The legacy chunk files are not accepted as ETL input. The new pipeline builds from the explicitly allowlisted source datasets only.
- The canonical ETL has regression tests for generic high-entropy API-key-like values, preservation of function names and surrounding code, and exclusion of paused ShareChat/TCA sources.
- These findings remain a separate remediation item. If any credential is confirmed live, revoke/rotate it at its issuer; removing a string from the archive does not revoke a credential.
- Keep the original finding count and file mapping for later review. Never paste raw values into issues, commits, or reports.

## Limitations
The five Gitleaks matches are historical detections, not proof that a credential is currently valid. The new ETL regression fixtures are synthetic representatives of the detection class; they do not reproduce the undisclosed matched values.
