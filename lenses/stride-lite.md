# Lens: STRIDE-lite

For each trust boundary / data flow in scope, ask briefly:

| Threat | Question |
|---|---|
| **S**poofing | Can someone pretend to be another user/service? How is identity verified (tokens, mTLS, sessions)? |
| **T**ampering | Can data be modified in transit/at rest/in queues without detection? Input validation? |
| **R**epudiation | Can an actor deny an action? Are there audit logs with who/what/when? |
| **I**nformation disclosure | Personal/secret data in logs, dumps, errors, URLs, caches, backups? Privacy-law exposure (GDPR, LGPD…)? |
| **D**enial of service | Unbounded inputs, missing rate limits/timeouts, expensive queries, retry storms? |
| **E**levation of privilege | Missing authorization checks, IDOR, overly broad service accounts? |

Output only the relevant threats with a concrete scenario, impact and mitigation.
