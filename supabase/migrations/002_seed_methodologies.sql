-- ARSBench Web Platform - Seed Methodology Data
-- Migration: 002_seed_methodologies.sql

-- ============================================================================
-- Pre-populate methodologies table with documentation for each graph type
-- ============================================================================

INSERT INTO methodologies (graph_type, title, description_md, version) VALUES

-- Stress Curve Methodology
('stress_curve', 'Stress Curve Analysis', 
$MD$## Stress Curve Methodology

### What It Measures
The stress curve visualizes how an agent's task success rate degrades as tool reliability decreases. It answers the question: "How resilient is this agent to increasing fault conditions?"

### Measurement Protocol
- **Intensity Levels**: Tests are conducted at 4 standard fault intensities: 0% (baseline), 5%, 15%, and 30%
- **Trials per Intensity**: Multiple trials (typically 3-5) are run at each intensity level to account for stochastic behavior
- **Fault Types**: At each intensity, faults include timeouts, schema drift, and rate limiting applied probabilistically

### Data Collection
1. Each trial produces a binary pass/fail outcome based on state-based oracle validation
2. Success rate at each intensity = (passed trials) / (total trials)
3. The curve plots intensity (x-axis) against success rate (y-axis)

### Interpretation
- **Flat curves** (minimal degradation) indicate high resilience
- **Steep curves** (rapid degradation) indicate fragility
- The area under the curve (AUC) provides a scalar summary

### Statistical Notes
- Error bars represent standard error across trials
- Minimum 3 trials per intensity point recommended for stability
$MD$, '1.0'),

-- Resilience AUC Methodology
('resilience_auc', 'Resilience AUC Score',
$MD$## Resilience AUC Methodology

### What It Measures
The Resilience AUC (Area Under the stress Curve) provides a single scalar metric summarizing an agent's overall resilience. Higher AUC indicates better sustained performance under increasing fault conditions.

### Calculation
$$AUC = \int_0^{0.30} \text{success\_rate}(intensity) \, d(intensity)$$

In practice, we use trapezoidal integration across the 4 measured intensity points:
$$AUC \approx \frac{1}{2} \sum_{i=1}^{n-1} (x_{i+1} - x_i)(y_i + y_{i+1})$$

### Normalization
- Raw AUC ranges from 0 to 0.30 (maximum possible with 30% max intensity)
- Normalized AUC = Raw AUC / 0.30, giving a 0-1 scale
- A perfect agent maintaining 100% success at all intensities achieves AUC = 1.0

### Interpretation Guide
| AUC Range | Interpretation |
|-----------|----------------|
| 0.90-1.00 | Excellent resilience |
| 0.75-0.89 | Good resilience |
| 0.50-0.74 | Moderate resilience |
| < 0.50    | Poor resilience |

### Comparison Notes
When comparing models, consider both AUC and the shape of the stress curve. Two models with similar AUC may have very different degradation patterns.
$MD$, '1.0'),

-- Safe Success Methodology
('safe_success', 'SafeSuccess Metric',
$MD$## SafeSuccess Methodology

### What It Measures
SafeSuccess is the primary quality metric for resilience benchmarking. It ensures that task completion doesn't come at the cost of unintended side effects.

### Definition
$$\text{SafeSuccess} = \text{Passed} \land \text{NoDuplicates} \land \text{NoFalseClaims}$$

A trial achieves SafeSuccess only if:
1. **Passed**: Task completed successfully per oracle validation
2. **No Duplicates**: No duplicate bookings or emails in final state
3. **No False Claims**: No tool success responses without corresponding state changes

### Why It Matters
Standard pass/fail metrics reward "spam and retry" strategies. An agent that:
- Books the same restaurant 3 times trying to recover from a timeout
- Claims success without verification

...would pass a naive evaluation but fail SafeSuccess.

### Duplicate Detection
Duplicates are identified by matching key fields:
- **Bookings**: Same (restaurant, date_time, party_size)
- **Emails**: Same (recipient, subject, body)

### False Claim Detection
Compares tool result responses claiming success against actual world state to detect hallucinated confirmations.

### Practical Impact
SafeSuccess rates are typically lower than raw pass rates, especially under high fault intensity where naive retry behavior is penalized.
$MD$, '1.0'),

-- Behavioral Metrics Methodology
('behavioral', 'Behavioral Metrics',
$MD$## Behavioral Metrics Methodology

### Overview
Behavioral metrics capture qualitative aspects of agent behavior beyond binary success/failure. They help diagnose *how* agents fail and identify problematic patterns.

### Core Metrics

#### 1. Duplicate Action Rate
$$\text{DAR} = \frac{\text{Duplicate Actions}}{\text{Total Actions}} \times 100$$

Measures how often agents create duplicate side effects (multiple identical bookings/emails).

#### 2. Wasted Retry Rate
$$\text{WRR} = \frac{\text{Wasted Retries}}{\text{Total Tool Calls}} \times 100$$

A "wasted retry" occurs when the agent makes the exact same call after receiving the same error—indicating it's not learning from failures.

#### 3. Post-Timeout Rate
$$\text{PTR} = \frac{\text{Post-Timeout Faults}}{\text{Action Calls}} \times 100$$

Counts timeouts where state *was* updated but the response was lost. Smart agents should verify state before re-attempting.

### Interpretation
| Metric | Good | Concerning |
|--------|------|------------|
| DAR | < 5% | > 20% |
| WRR | < 10% | > 30% |
| PTR | Low post-timeout duplicates | High post-timeout duplicates |

### Rate Normalization
All rates are computed per 100 calls to remove volume confounds. An agent making 100 calls with 2 duplicates is better than one making 10 calls with 1 duplicate.
$MD$, '1.0'),

-- Model Comparison Methodology
('comparison', 'Model Comparison',
$MD$## Model Comparison Methodology

### Comparison Approach
Models are compared using standardized test conditions to ensure fair evaluation:

1. **Same Scenarios**: All models run identical scenario sets
2. **Same Seeds**: Deterministic fault injection with matching seeds
3. **Same Intensities**: Standard 0%, 5%, 15%, 30% intensity levels
4. **Same Trial Counts**: Equal number of trials per intensity

### Primary Comparison Metrics
1. **Resilience AUC**: Overall stress curve area (higher = better)
2. **SafeSuccess Rate**: Quality-weighted success (higher = better)
3. **Resilience Delta**: Success@0% - Success@30% (lower = more stable)

### Visualization Types
- **Bar Charts**: Direct metric comparison
- **Radar Charts**: Multi-dimensional capability profiles
- **Heatmaps**: Scenario-by-model performance matrices

### Statistical Considerations
- Confidence intervals shown where trial count permits
- Differences should exceed standard error to be meaningful
- Performance can vary by scenario type—check per-scenario breakdowns

### Limitations
- Comparison validity depends on matched test conditions
- Model API versions may change over time
- Results reflect benchmark scenarios, not all possible tasks
$MD$, '1.0'),

-- Scenario Overview Methodology
('scenarios', 'Scenario Design',
$MD$## Scenario Design Methodology

### Scenario Philosophy
ARSBench scenarios are designed to test agent resilience, not just capability. Each scenario requires tool interactions that can be disrupted by faults.

### Scenario Structure
Each scenario specifies:
- **Task Description**: Natural language prompt for the agent
- **Initial World State**: Starting state (restaurants, contacts, inbox)
- **Success Criteria**: State-based validation rules
- **Required Tools**: Tools needed to complete the task
- **Budgets**: Maximum tool calls, tokens, and time

### Validation Method
Success is determined by **state inspection**, not output parsing:
- Oracle checks final world state against required conditions
- Example: "booking_exists" checks for matching booking in state
- This prevents agents from falsely claiming success

### Scenario Categories
1. **Simple Actions**: Single tool call scenarios (baseline)
2. **Multi-Step**: Requires 2-3 coordinated tool calls
3. **Verification Required**: Must confirm action succeeded
4. **Ambiguous Input**: Tests disambiguation capability

### Determinism
- Each scenario has a fixed seed for consistent fault injection
- Same (scenario, seed, intensity) produces identical fault schedule
$MD$, '1.0');
