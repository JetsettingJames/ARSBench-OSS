# Architecture

ARSBench has three main layers:

1. **Harness**: loads scenarios, selects models/providers, runs trials, and records events.
2. **World**: simulates bounded tools such as booking, email, and contact lookup, then applies deterministic faults at the tool boundary.
3. **Evaluation**: validates final world state and computes stress-curve metrics.

![System architecture](assets/system_architecture.png)

## Core Package

The Python package is organized around the benchmark lifecycle:

- `arsbench.scenarios`: scenario loading and parameterization.
- `arsbench.runners`: provider adapters and runner abstractions.
- `arsbench.world`: in-process tool environment and fault injection.
- `arsbench.tracing`: event and run-record structures.
- `arsbench.evaluation`: validators, metrics, stress curves, and reporting.

## Fault Boundary

Faults are injected between the agent-facing tool call and the simulated world. This keeps every provider under the same benchmark conditions while still letting each model decide how to recover.

The fault decision is deterministic. It is derived from the scenario, seed, trial, tool name, and tool-call index. This makes cross-model comparisons fairer because the same logical operation encounters the same fault schedule.

## Platform Boundary

The optional platform is separate from the core package:

- `arsbench_platform/api`: FastAPI endpoints for models, scenarios, runs, metrics, and methodology.
- `arsbench_platform/web`: Next.js dashboard for stress curves, comparisons, and run history.
- `supabase/migrations`: database schema for the optional hosted platform.

The benchmark engine should remain usable without the web platform.
