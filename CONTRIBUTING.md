# Contributing

Thank you for considering a contribution to ARSBench.

## Local Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

For dashboard work:

```bash
cd arsbench_platform/web
npm install
npm run build
```

## Contribution Guidelines

- Keep benchmark semantics stable unless the change is explicitly about methodology.
- Add or update tests when changing scenarios, validators, fault injection, metrics, or provider behavior.
- Include scenario IDs, seeds, model versions, and fault intensities when reporting benchmark results.
- Do not commit secrets, `.env` files, raw private traces, local caches, or generated dependency folders.
- Prefer small, reviewable changes with clear validation evidence.

## Pull Request Checklist

- Relevant tests pass.
- Markdown links and referenced assets resolve.
- Public docs do not include private deployment targets or credentials.
- Methodology changes are documented in `docs/EVALUATION.md`.
