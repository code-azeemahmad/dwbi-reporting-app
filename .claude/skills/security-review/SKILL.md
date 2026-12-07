---
name: security-review
description: Perform a focused security review of an implementation or design.
---

# Security Review Skill

## Workflow
1. Identify assets, trust boundaries, actors, and entry points.
2. Trace authentication and authorization to the data access layer.
3. Check department isolation and reporter visibility.
4. Review image upload/download and S3 object lifecycle.
5. Review secrets, validation, logging, errors, and abuse controls.
6. Report findings with evidence, severity, impact, and remediation.

## Guardrails
- Review only unless remediation is explicitly requested.
- No production or AWS access without explicit authorization.
