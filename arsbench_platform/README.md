# ARSBench Platform

This directory contains the optional ARSBench platform:

- `api/`: FastAPI backend for models, scenarios, runs, metrics, and methodology.
- `web/`: Next.js dashboard for stress curves, leaderboards, comparisons, and run details.

The platform is source-available as part of the repository, but the core benchmark package under `src/arsbench/` can be used without it.

## Local Backend

```bash
cd arsbench_platform/api
pip install -r requirements.txt
uvicorn main:app --reload --port 8080
```

Use `.env.example` at the repository root as the starting point for required environment variables.

## Local Dashboard

Use Node 20 or newer for the dashboard.

```bash
cd arsbench_platform/web
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_URL=http://localhost:8080`.

## Notes

This public copy does not include private deployment settings. Add deployment workflows and cloud configuration in your own environment.
