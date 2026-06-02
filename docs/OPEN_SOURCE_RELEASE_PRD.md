# PRD: Open-Source Release Cleanup

## Objective

Create a clean, public-ready copy of ARSBench in a new folder, `ARSBench-open-source/`, so it can be reviewed and committed as a standalone open-source release candidate.

The release should present ARSBench as a research benchmark for measuring tool-using agent resilience under deterministic fault injection. The priority is public safety, clear documentation, and a concise onboarding experience. Code refactoring is explicitly secondary unless required to make the public copy install, test, or run.

## Background

ARSBench currently contains several distinct surfaces:

- Core Python benchmark package: `src/arsbench/`
- Tests and scenarios: `tests/`, `src/arsbench/scenarios/`
- FastAPI and Next.js platform: `arsbench_platform/`
- Supabase and deployment files: `supabase/`, `deployment/`, `.github/workflows/`
- Public-facing docs: `README.md`, `docs/*.md`
- Report source, diagrams, and compiled artifacts: `arsbench_report/`
- Results and generated charts: `results/model_comparison/`
- Internal or personal material: `docs/apprenticeship/`, `docs/report-planning/`, local agent folders, environment files, build outputs, and old platform copies

The open-source release should be a curated export, not a raw copy of the current workspace.

## Users

- Researchers evaluating agent resilience under tool faults.
- Engineers comparing LLM providers or agent frameworks before deployment.
- Contributors who want to run scenarios, inspect metrics, or extend the benchmark.
- Reviewers who need a concise explanation of the benchmark without reading the full project report.

## Success Criteria

- A new `ARSBench-open-source/` folder exists and is self-contained enough to review as a candidate public repository.
- The public copy contains only allowlisted code, docs, diagrams, tests, examples, and configuration.
- No secrets, private deployment identifiers, personal apprenticeship files, local agent state, generated dependency folders, or raw build artifacts are copied.
- The root README is rewritten to be concise and public-facing, with report-derived diagrams included or linked.
- Public markdown is cleaned for stale claims, duplicated docs, internal wording, and obvious broken links.
- Standard open-source files are present: `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `.env.example`, and citation guidance.
- Validation evidence is recorded before the release candidate is considered complete.

## Non-Goals

- Do not refactor code for style or architecture unless needed for packaging, import, or test correctness.
- Do not change benchmark semantics, scoring, fault injection, scenarios, or evaluation methodology.
- Do not add new providers, endpoints, scenarios, UI features, or deployment features.
- Do not rewrite the academic report except to extract public-safe diagrams and factual summary content.
- Do not publish apprenticeship, assessment, local runtime, or personal workflow material.
- Do not preserve internal AWS, Vercel, Supabase, or account-specific deployment details in public docs.

## Release Cutline

### Include by Default

- `src/arsbench/`
- `tests/`
- `examples/`
- `pyproject.toml`
- `.gitignore`, after review
- `README.md`, rewritten
- Selected `docs/*.md`, after cleanup
- `arsbench_platform/api/`, if platform source remains part of the public release
- `arsbench_platform/web/`, excluding build outputs and local env files
- `arsbench_platform/README.md`, rewritten as local setup docs only
- `supabase/migrations/`, if the platform remains included
- Selected scripts under `scripts/`, after checking for credentials and environment assumptions
- Selected diagrams copied into `docs/assets/`

### Exclude by Default

- `.env`, `.env.local`, and any other `.env*` containing real values
- `.agents/`, `.claude/`, `.codex/`, `.cursor/`, `.omx/`, `.aws/`
- `node_modules/`, `.next/`, caches, `__pycache__/`, `.pytest_cache/`
- `src/arsbench.egg-info/`
- `platform_old/`
- `docs/apprenticeship/`
- `docs/report-planning/`
- `arsbench_report/report.pdf`, LaTeX build files, feedback files, and personal report artifacts
- Root LaTeX logs such as `report.log`, `report.aux`, `report.toc`, `texput.log`
- Raw benchmark traces, debug runs, and generated result dumps
- Deployment files with hardcoded account IDs, ARNs, service URLs, or public ingress defaults

### Review Before Including

- `arsbench_report/diagrams/system_architecture.png`
- `arsbench_report/diagrams/system_architecture.mmd`
- `arsbench_report/diagrams/ui_dashboard.png`
- `arsbench_report/diagrams/ui_leaderboard.png`
- `arsbench_report/diagrams/ui_comparison.png`
- `results/model_comparison/COMPREHENSIVE_ANALYSIS.md`
- `results/model_comparison/*.png`
- `.github/workflows/*`
- `deployment/*`
- `scripts/deploy-api.sh`

## Documentation Requirements

### Root README

The root README should be short enough for first-time readers to scan. Target 120-170 lines.

Required sections:

- What ARSBench is
- Why agent resilience under tool faults matters
- Key concepts: fault intensity, deterministic fault injection, environment-state validation, SafeSuccess, stress curves, AUC
- Quick start for the core Python package
- Optional platform quick start, if the platform is included
- Repository layout
- One compact architecture diagram
- Links to deeper docs
- Development commands
- License, citation, and contribution links

Remove from the README:

- Full endpoint catalog
- Long JSON schema examples
- Cloud deployment instructions
- Internal organisation context
- Academic marking, planning, or apprenticeship language
- Conflicting version and intensity claims

### Diagrams

Include 2-4 high-signal diagrams, derived from the report and existing docs:

- System architecture: prefer `arsbench_report/diagrams/system_architecture.png` or a cleaned Mermaid equivalent.
- Execution or fault-injection flow: derive from `docs/00_architecture_diagrams.md`.
- Stress curve or model comparison chart: use a curated public result figure only if the data is intended for release.
- Dashboard screenshot: include only in platform docs, not as the main README visual.

All README-referenced diagrams must exist in the public copy under `docs/assets/` and render locally.

### Markdown Cleanup

Clean or replace these files in the public copy:

- `README.md`: rewrite as concise public onboarding.
- `docs/README.md`: update reading order, remove "NEW" wording, and align with current benchmark terminology.
- `docs/00_architecture_diagrams.md` and `docs/07_system_diagrams.md`: merge or choose one canonical diagram source.
- `docs/03_mcp_server.md`: mark MCP as historical or optional if the current benchmark runs in process by default.
- `docs/05_evaluation_scoring.md`: align old ARS formula language with current SafeSuccess and AUC terminology.
- `docs/SPEC.md`: either replace with current architecture or mark as historical planning material.
- `arsbench_platform/README.md`: remove production URLs, account IDs, ARNs, and deploy instructions tied to the current private environment.

## Open-Source Baseline Files

Add these to the public copy:

- `LICENSE`: MIT, matching `pyproject.toml`.
- `CONTRIBUTING.md`: local setup, test commands, contribution expectations.
- `SECURITY.md`: vulnerability reporting process with no private contact secrets.
- `CODE_OF_CONDUCT.md`: standard contributor conduct.
- `.env.example`: placeholders for provider keys and platform settings.
- `CITATION.cff` or `docs/CITATION.md`: research citation guidance.
- Optional `.github/ISSUE_TEMPLATE/` and `.github/PULL_REQUEST_TEMPLATE.md`.

## Validation Requirements

Run validation from inside `ARSBench-open-source/`.

Minimum checks:

- Secret scan for common token patterns, `.env` files, AWS account IDs, ARNs, Supabase service keys, OpenAI/Anthropic keys, and private URLs.
- Confirm excluded folders are absent.
- Confirm all README image links resolve.
- Confirm copied markdown files have no obvious broken local links.
- Python import smoke check: `python -c "import arsbench"`.
- Python tests: run the smallest reliable test subset first, then the broader suite if practical.
- Package metadata check: version in README and `pyproject.toml` are aligned.
- Scenario loading check: bundled JSON scenarios can be discovered from the clean copy.
- Web check, if platform is included: `npm install` and `npm run build` from `arsbench_platform/web`.

Validation should record commands run, passing/failing status, and any remaining known gaps.

## Execution Plan

1. Define the copy manifest.
   - Produce an allowlist and denylist before copying.
   - Prefer explicit paths over glob-heavy copying.

2. Create `ARSBench-open-source/`.
   - Copy only allowlisted files.
   - Do not copy environment files, local state, dependencies, caches, or generated build outputs.

3. Add baseline open-source files.
   - Use MIT license text.
   - Create practical contribution, security, environment, and citation docs.

4. Rewrite the README.
   - Keep it concise.
   - Include one architecture diagram and links to deeper docs.
   - Avoid report-style background length.

5. Clean public markdown.
   - Remove stale, duplicate, internal, or deployment-specific content.
   - Align terminology across README, docs, and platform docs.

6. Curate diagrams and assets.
   - Copy selected report-derived visuals to `docs/assets/`.
   - Ensure every referenced image is present and public-safe.

7. Scrub CI and deployment.
   - Replace deploy workflows with build/test workflows, or remove deployment workflows from the public copy.
   - Remove hardcoded private cloud identifiers.

8. Validate and iterate.
   - Run the validation checklist.
   - Fix public-copy issues only; avoid refactoring the source repo.

## Risks

- The working tree is currently dirty, including modified report and web files. The release copy must not assume tracked state is clean.
- Some generated or private-looking artifacts are tracked, so relying on `git ls-files` alone is unsafe.
- Existing docs conflict on MCP vs in-process execution and on fault intensity values.
- Deployment docs include private cloud identifiers and must be scrubbed.
- Scenario JSON packaging may need verification so the Python package works outside the source tree.
- Public result charts may be useful but need a deliberate release decision because they may imply benchmark claims.

## Agent Discovery Summary

This PRD was informed by three delegated discovery lanes:

- Documentation lane: identified README structure, report-derived diagrams, and markdown cleanup targets.
- Inventory lane: mapped repo structure, missing OSS files, generated/private-looking artifacts, and clean-copy risks.
- Planning lane: recommended a curated export with explicit allowlist/denylist, validation gates, and code refactoring out of scope.

## Completion Definition

The task is complete when `ARSBench-open-source/` exists, the README and markdown are cleaned, selected diagrams are included, baseline OSS files are present, validation has been run from the clean copy, and the final report lists every validation command and unresolved risk.
