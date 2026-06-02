# Security Policy

ARSBench is research software that can execute model providers and write benchmark outputs. Treat provider keys, database credentials, and raw traces as sensitive.

## Reporting Vulnerabilities

Please open a private security advisory if your hosting platform supports it, or contact the repository maintainers through the public project issue tracker without disclosing exploit details.

Include:

- Affected version or commit.
- Reproduction steps.
- Expected and observed behavior.
- Any known exposure of credentials, traces, or deployment details.

## Handling Secrets

- Never commit `.env` files or real provider keys.
- Use `.env.example` for placeholder configuration.
- Store deployment secrets in your hosting provider or CI secret manager.
- Scrub benchmark traces before publishing if they contain prompts, model outputs, or operational details you cannot share.
