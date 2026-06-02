# Release Validation

Use this file to record validation for the public release candidate.

## Commands

```bash
find . -name ".env*" -not -name ".env.example" -print
find . -type d \( -name node_modules -o -name .next -o -name __pycache__ -o -name .pytest_cache \) -print
python -c "import arsbench; print(arsbench.__version__)"
python - <<'PY'
from pathlib import Path
from arsbench.scenarios.loader import ScenarioLoader
print(len(ScenarioLoader(Path("src/arsbench/scenarios/pack_v1")).load_pack()))
PY
pytest
```

For the optional dashboard:

```bash
cd arsbench_platform/web
npm install
npm run build
```

## Results

Validation run from `ARSBench-open-source/` on 2026-06-02.

| Check | Result | Evidence |
| --- | --- | --- |
| Env file scan | PASS | `find . -name ".env*" -not -name ".env.example" -print` returned no files. |
| Generated/cache folder scan | PASS | `find . -type d (...) -print` returned no `node_modules`, `.next`, `__pycache__`, `.pytest_cache`, local agent state, old platform, or egg-info folders after cleanup. |
| Build artifact scan | PASS | No `.aux`, `.log`, `.lof`, `.lot`, `.toc`, `.out`, `.tsbuildinfo`, `.DS_Store`, `.pdf`, or `.docx` files remain. |
| Secret/private identifier scan | PASS | Regex scan found no provider keys, AWS ARNs/account IDs, private App Runner URLs, Supabase project URLs, or personal report identifiers. |
| Import smoke check | PASS | `PYTHONPATH=src python -c "import arsbench; print(arsbench.__version__)"` returned `0.1.0`. |
| Scenario loading | PASS | `ScenarioLoader(Path("src/arsbench/scenarios/pack_v1")).load_pack()` loaded 20 scenarios. |
| Python tests | PASS | `PYTHONPATH=src python -m pytest -q` passed: 395 passed, 22 skipped, 1 warning. |
| Python lint | PASS | `ruff check src tests` passed. |
| Fallback/workaround audit | PASS | Replaced silent PASSFAIL write skipping with explicit failure, and documented validator compatibility boundaries for legacy trace-owned records versus current World-layer records. Follow-up scan over flagged files found no fallback/workaround markers. |
| Web dependency install | PARTIAL | `npm install` completed, but local Node is `18.17.0`; npm reported engine warnings because Next.js 15 requires `^18.18.0 || ^19.8.0 || >=20.0.0`. It also reported 9 npm audit findings in dependencies. |
| Web build | BLOCKED | `npm run build` failed before compilation because local Node is `18.17.0`, below Next.js 15's minimum requirement. Re-run with Node 20 before publishing. |

## Curated Test Notes

The public copy excludes stale tests that targeted removed or renamed surfaces, including the old CLI, old tracing event names, old validator class names, and obsolete runner APIs. Remaining tests pass against the current copied code.
