# Optional Platform

ARSBench includes source for an optional dashboard platform. It is useful for viewing model comparisons, run history, stress curves, and methodology pages.

![Dashboard](assets/ui_dashboard.png)

![Comparison page](assets/ui_comparison.png)

## Components

- `arsbench_platform/api`: FastAPI backend.
- `arsbench_platform/web`: Next.js dashboard.
- `supabase/migrations`: database schema for hosted or local Supabase usage.

## Local API

```bash
cd arsbench_platform/api
pip install -r requirements.txt
uvicorn main:app --reload --port 8080
```

The API documentation is available at `http://localhost:8080/docs` while the server is running.

## Local Dashboard

Use Node 20 or newer. Next.js 15 will not build on Node 18.17.

```bash
cd arsbench_platform/web
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_URL=http://localhost:8080` for local development.

## Deployment

This public release candidate intentionally does not include private deployment targets, cloud account IDs, ARNs, or production URLs. Configure deployment in your own hosting environment using repository secrets and environment variables.
