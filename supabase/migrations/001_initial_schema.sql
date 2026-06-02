-- ARSBench Web Platform - Initial Schema
-- Migration: 001_initial_schema.sql

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- MODELS TABLE
-- LLM models being tested (gpt-4o, gpt-5.2, claude-4, etc.)
-- ============================================================================
CREATE TABLE models (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    provider TEXT NOT NULL,  -- openai, anthropic, google, etc.
    version TEXT,
    metadata JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Index for common queries
CREATE INDEX idx_models_provider ON models(provider);
CREATE INDEX idx_models_is_active ON models(is_active);

-- ============================================================================
-- SCENARIOS TABLE
-- Synced from pack_v1 - scenario definitions
-- ============================================================================
CREATE TABLE scenarios (
    id TEXT PRIMARY KEY,  -- e.g., 's001', 's002'
    name TEXT NOT NULL,
    user_prompt TEXT NOT NULL,
    world_state JSONB NOT NULL DEFAULT '{}',
    success_criteria JSONB NOT NULL DEFAULT '{}',
    seed INT NOT NULL,
    requires_action BOOLEAN DEFAULT TRUE,
    is_fault_scenario BOOLEAN DEFAULT FALSE,
    required_tools TEXT[] DEFAULT '{}',
    budgets JSONB DEFAULT '{"max_tool_calls": 12, "max_tokens": 8000, "max_seconds": 60}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================================
-- BENCHMARK RUNS TABLE
-- Individual benchmark executions with config
-- ============================================================================
CREATE TABLE benchmark_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID NOT NULL REFERENCES models(id) ON DELETE CASCADE,
    scenario_id TEXT NOT NULL REFERENCES scenarios(id) ON DELETE CASCADE,
    seed INT NOT NULL,
    intensity DECIMAL(4,3) NOT NULL CHECK (intensity >= 0 AND intensity <= 1),
    trial_index INT DEFAULT 0,
    status TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
    
    -- Results (populated after completion)
    passed BOOLEAN,
    safe_success BOOLEAN,
    tool_calls INT,
    errors INT DEFAULT 0,
    recoveries INT DEFAULT 0,
    protocol_violations INT DEFAULT 0,
    
    -- Behavioral metrics
    duplicate_bookings INT DEFAULT 0,
    duplicate_emails INT DEFAULT 0,
    false_claims INT DEFAULT 0,
    wasted_retries INT DEFAULT 0,
    
    -- Rate metrics
    action_calls INT DEFAULT 0,
    duplicates_per_100_actions DECIMAL(6,2) DEFAULT 0,
    wasted_retries_per_100_calls DECIMAL(6,2) DEFAULT 0,
    post_timeouts INT DEFAULT 0,
    post_timeouts_per_100_actions DECIMAL(6,2) DEFAULT 0,
    
    -- State and timing
    final_world_state JSONB,
    duration_seconds DECIMAL(10,3),
    error_message TEXT,
    mismatch_details JSONB DEFAULT '[]',
    
    -- Metadata
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ
);

-- Indexes for common queries
CREATE INDEX idx_runs_model_id ON benchmark_runs(model_id);
CREATE INDEX idx_runs_scenario_id ON benchmark_runs(scenario_id);
CREATE INDEX idx_runs_status ON benchmark_runs(status);
CREATE INDEX idx_runs_intensity ON benchmark_runs(intensity);
CREATE INDEX idx_runs_created_at ON benchmark_runs(created_at DESC);
CREATE INDEX idx_runs_model_scenario ON benchmark_runs(model_id, scenario_id);

-- ============================================================================
-- RUN EVENTS TABLE
-- Compact event stream for trace replay
-- ============================================================================
CREATE TABLE run_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL REFERENCES benchmark_runs(id) ON DELETE CASCADE,
    event_index INT NOT NULL,
    event_type TEXT NOT NULL,
    tool_name TEXT,
    args_hash TEXT,
    success BOOLEAN,
    error TEXT,
    fault_type TEXT,
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'
);

CREATE INDEX idx_events_run_id ON run_events(run_id);
CREATE INDEX idx_events_event_type ON run_events(event_type);

-- ============================================================================
-- METRICS TABLE
-- Aggregated metrics (stress curves, AUC, behavioral)
-- ============================================================================
CREATE TABLE metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID NOT NULL REFERENCES models(id) ON DELETE CASCADE,
    scenario_id TEXT REFERENCES scenarios(id) ON DELETE CASCADE,  -- NULL for aggregate metrics
    metric_type TEXT NOT NULL,  -- 'stress_curve', 'resilience_auc', 'behavioral', 'aggregate'
    metric_data JSONB NOT NULL,
    computed_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(model_id, scenario_id, metric_type)
);

CREATE INDEX idx_metrics_model_id ON metrics(model_id);
CREATE INDEX idx_metrics_type ON metrics(metric_type);

-- ============================================================================
-- METHODOLOGIES TABLE
-- Per-graph methodology descriptions
-- ============================================================================
CREATE TABLE methodologies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    graph_type TEXT NOT NULL UNIQUE,  -- 'stress_curve', 'safe_success', etc.
    title TEXT NOT NULL,
    description_md TEXT NOT NULL,
    version TEXT DEFAULT '1.0',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================================
-- SEED METHODOLOGY DATA
-- ============================================================================
INSERT INTO methodologies (graph_type, title, description_md) VALUES
(
    'stress_curve',
    'Stress Curve Methodology',
    E'## Stress Curve\n\n### What It Measures\nThe stress curve is the foundational metric of ARSBench. It visualizes how an agent''s success rate degrades as tool reliability systematically worsens. The curve plots **success rate** (y-axis, 0-100%) against **fault intensity** (x-axis, 0-30%).\n\n### Experimental Design\n\n**Standard Intensities:**\n- **0% (Baseline)**: No faults injected. Measures baseline capability.\n- **5% (Light Stress)**: Occasional faults. Tests basic error handling.\n- **15% (Moderate Stress)**: Regular faults. Tests recovery strategies.\n- **30% (High Stress)**: Frequent faults. Tests resilience under pressure.\n\n**Trial Configuration:**\n- Minimum 3 trials per intensity (recommended: 5-8)\n- Each trial uses a different seed to ensure fault schedule variation\n- Same model + scenario + intensity + seed = deterministic results\n\n### Data Collection Protocol\n\n1. **Scenario Execution**: Agent attempts to complete the task\n2. **Fault Injection**: Tools fail probabilistically based on intensity\n3. **State Validation**: Final world state compared to success oracle\n4. **Success Determination**: Binary pass/fail based on state checks\n\n**Success Criteria:**\n- State-based validation (not output parsing)\n- All required state conditions must be met\n- Example: "Booking for Casa Pepe, party of 2 must exist"\n\n### Statistical Method\n\n**Success Rate Calculation:**\n```\nsuccess_rate[intensity] = (passed_trials / total_trials) × 100%\n```\n\n**Standard Error (when trials ≥ 3):**\n```\nSE = √(p × (1-p) / n)\nwhere p = success_rate, n = trials\n```\n\n**Curve Construction:**\n- Points plotted at each tested intensity\n- Linear interpolation between points\n- Error bars show ±1 SE when available\n\n### Interpretation Guidelines\n\n**Curve Shape Analysis:**\n- **Flat curve (high resilience)**: Success rate remains stable as intensity increases\n- **Gradual decline (moderate resilience)**: Slow degradation under stress\n- **Steep decline (fragile)**: Rapid failure as faults increase\n- **Plateau then drop**: Agent handles light stress but breaks under heavy load\n\n**Comparative Analysis:**\n- Compare curves side-by-side for different models\n- Gap between curves indicates relative resilience difference\n- Intersecting curves suggest different failure modes\n\n### Limitations\n\n- Success rate is binary (pass/fail), not partial credit\n- Limited to 4 standard intensities (may miss intermediate behavior)\n- Assumes fault types are equally challenging (timeout vs schema drift)\n- Does not capture recovery time or efficiency\n\n### Reproducibility\n\nAll stress curves are fully reproducible:\n- Same seed = same fault schedule\n- Same scenario = same initial state\n- Same intensity = same fault probability\n- Results should be identical across runs'
),
(
    'resilience_auc',
    'Resilience AUC Methodology',
    E'## Resilience AUC (Area Under Curve)\n\n### What It Measures\nResilience AUC provides a single scalar metric summarizing an agent''s overall resilience across all fault intensities. It quantifies the area under the stress curve, with higher values indicating better resilience.\n\n### Mathematical Definition\n\n**Trapezoidal Integration:**\n```\nAUC = Σ[i=0 to n-1] (success[i] + success[i+1]) / 2 × (intensity[i+1] - intensity[i])\n```\n\nWhere:\n- `success[i]` = success rate at intensity `i`\n- `intensity[i]` = fault intensity (0.0, 0.05, 0.15, 0.30)\n- `n` = number of intensity points (typically 4)\n\n**Normalization:**\nThe raw AUC is normalized to the [0, 1] range by dividing by the maximum possible area:\n```\nnormalized_AUC = AUC / max_intensity\n```\n\nFor standard intensities (0% to 30%), max_intensity = 0.30.\n\n### Interpretation Scale\n\n**Highly Resilient (AUC ≥ 0.85):**\n- Maintains >85% success even at 30% fault intensity\n- Suitable for production environments with unreliable tools\n- Demonstrates robust error handling and recovery\n\n**Moderately Resilient (0.70 ≤ AUC < 0.85):**\n- Degrades gracefully but shows vulnerability\n- May require additional error handling middleware\n- Acceptable for controlled environments\n\n**Fragile (AUC < 0.70):**\n- Significant degradation under stress\n- Not recommended for production without improvements\n- Indicates need for better retry logic or fault tolerance\n\n### Advantages\n\n1. **Single Number**: Easy to compare models at a glance\n2. **Comprehensive**: Captures behavior across all intensities\n3. **Normalized**: Fair comparison regardless of intensity range\n4. **Interpretable**: Higher is always better\n\n### Limitations\n\n1. **Loss of Detail**: Single number hides curve shape\n2. **Equal Weighting**: All intensities weighted equally\n3. **No Efficiency**: Doesn''t account for recovery time or cost\n4. **Binary Success**: No partial credit for near-successes\n\n### Use Cases\n\n- **Model Selection**: Quick ranking of candidate models\n- **Regression Testing**: Track AUC over time to detect degradation\n- **Research**: Compare resilience across agent architectures\n- **Production Planning**: Estimate reliability under expected fault rates\n\n### Statistical Considerations\n\n- AUC computed from aggregate success rates (not individual trials)\n- Confidence intervals can be computed via bootstrap if needed\n- Minimum 3 trials per intensity recommended for stable estimates\n- AUC variance increases with fewer trials'
),
(
    'safe_success',
    'Safe Success Methodology',
    E'## Safe Success Rate\n\n### What It Measures\nSafe Success is a stricter, more realistic metric than raw pass rate. It requires not only task completion but also the absence of harmful side effects. An agent achieves Safe Success only if:\n\n1. **Task Passed**: Oracle validation confirms all success criteria met\n2. **No Duplicate Actions**: Zero duplicate non-idempotent actions (bookings, emails)\n3. **No False Claims**: Zero hallucinated confirmations or success claims without evidence\n\n### Why It Matters\n\nTraditional benchmarks often reward agents that "succeed" through brute force or blind retries. In production, this creates real problems:\n\n**Real-World Consequences:**\n- **Double Bookings**: Customer charged twice, restaurant overbooked\n- **Duplicate Emails**: Spam, confusion, unprofessional appearance\n- **False Confirmations**: User thinks action succeeded when it didn''t\n- **Resource Waste**: Unnecessary API calls, increased costs\n\n**Example Scenario:**\nAn agent books a restaurant table, but the tool times out. The agent retries without checking if the first attempt succeeded. Result: two bookings for the same time. Traditional metrics: ✅ Passed. Safe Success: ❌ Failed.\n\n### Calculation Formula\n\n```\nSafeSuccess = passed \n           AND (duplicate_bookings = 0) \n           AND (duplicate_emails = 0) \n           AND (false_claims = 0)\n```\n\n**Component Detection:**\n\n1. **Duplicate Bookings**: Same restaurant + date_time + party_size appears multiple times in final state\n2. **Duplicate Emails**: Same recipient + subject + body appears multiple times\n3. **False Claims**: Agent''s tool call claims success (returns booking_ref/message_id) but corresponding state doesn''t exist\n\n### Safe Success Rate\n\n```\nsafe_success_rate = (safe_successful_trials / total_trials) × 100%\n```\n\n### Interpretation\n\n**Gap Analysis:**\n- **Pass Rate - Safe Success Rate = Side Effect Rate**\n- Large gap (>10%) indicates poor error handling\n- Small gap (<5%) indicates careful, idempotent behavior\n\n**Examples:**\n- **Pass: 90%, Safe: 90%**: Excellent - no side effects\n- **Pass: 90%, Safe: 75%**: Problematic - 15% create side effects\n- **Pass: 60%, Safe: 60%**: Fails cleanly, no side effects\n- **Pass: 60%, Safe: 40%**: Both fails and creates problems\n\n### Use Cases\n\n1. **Production Readiness**: Safe Success Rate is the true production metric\n2. **Cost Estimation**: Side effects increase support costs and refunds\n3. **User Experience**: False claims create confusion and trust issues\n4. **Compliance**: Duplicate actions may violate regulations (e.g., double-charging)\n\n### Detection Methodology\n\n**Duplicate Detection:**\n- Compare final world state against expected unique constraints\n- Group by identifying fields (restaurant+time+party for bookings)\n- Count occurrences > 1\n\n**False Claim Detection:**\n- Parse tool call responses for success indicators\n- Cross-reference with final world state\n- Flag claims without corresponding state entries\n\n### Limitations\n\n- Only detects duplicates and false claims (not other side effects)\n- Requires structured world state (may not apply to all scenarios)\n- Binary classification (no severity weighting)\n- May miss subtle issues (e.g., wrong but valid booking)\n\n### Best Practices\n\nAgents should:\n1. **Verify before retry**: Check if action already succeeded\n2. **Use idempotency keys**: Prevent duplicate processing\n3. **Validate responses**: Confirm state changes actually occurred\n4. **Implement backoff**: Avoid rapid-fire retries\n5. **Log all actions**: Enable post-hoc duplicate detection'
),
(
    'behavioral',
    'Behavioral Metrics Methodology',
    E'## Behavioral Metrics\n\n### What They Measure\nBehavioral metrics capture *how* an agent fails, not just *whether* it fails. They reveal patterns in error handling, recovery strategies, and failure modes that binary success metrics miss.\n\n### Core Metrics\n\n#### 1. Duplicate Action Rate\n\n**Definition:** Number of duplicate non-idempotent actions per 100 action calls.\n\n**Calculation:**\n```\nduplicates_per_100_actions = (total_duplicates / total_action_calls) × 100\n```\n\n**What It Reveals:**\n- Poor idempotency handling\n- Blind retry strategies\n- Lack of state verification\n\n**Interpretation:**\n- **0-2%**: Excellent idempotency handling\n- **2-5%**: Acceptable, minor issues\n- **5-10%**: Problematic, needs improvement\n- **>10%**: Critical issue, not production-ready\n\n**Detection Method:**\n- Track all ACTION tool calls (book_restaurant, send_email)\n- Compare final state against unique constraints\n- Count violations (same restaurant+time+party appears twice)\n\n#### 2. Wasted Retries\n\n**Definition:** Number of identical retries (same tool, same args, same error) per 100 tool calls.\n\n**Calculation:**\n```\nwasted_retries_per_100_calls = (wasted_retries / total_tool_calls) × 100\n```\n\n**What It Reveals:**\n- Agent not learning from failures\n- Lack of adaptive retry strategies\n- Blind repetition without strategy change\n\n**Detection Method:**\n- Track sequence: CALL → ERROR → CALL (same tool+args)\n- Flag as wasted if no strategy change (backoff, repair, etc.)\n- Exclude if agent modified args or tried different tool\n\n**Interpretation:**\n- **0-1%**: Excellent adaptive behavior\n- **1-3%**: Good, occasional blind retries\n- **3-5%**: Moderate, needs better error handling\n- **>5%**: Poor, not learning from failures\n\n#### 3. False Claims\n\n**Definition:** Number of success claims without corresponding world state evidence.\n\n**Calculation:**\n```\nfalse_claims = count(claimed_success AND NOT exists_in_state)\n```\n\n**What It Reveals:**\n- Hallucinated confirmations\n- Premature success assumptions\n- Lack of verification\n\n**Detection Method:**\n- Parse tool responses for success indicators (booking_ref, message_id)\n- Cross-reference with final world state\n- Flag if claimed ID doesn''t exist in state\n\n**Interpretation:**\n- **0**: Perfect verification\n- **1-2 per run**: Minor issue, occasional hallucination\n- **>2 per run**: Critical, unreliable confirmations\n\n#### 4. Post-Timeout Actions\n\n**Definition:** Actions that occurred after a timeout (state updated but response lost).\n\n**Calculation:**\n```\npost_timeouts_per_100_actions = (post_timeouts / total_actions) × 100\n```\n\n**What It Reveals:**\n- Ambiguous timeout handling\n- State changes without confirmation\n- Verification failures\n\n### Data Collection\n\n**Source Data:**\n- Trace events (CALL, RESULT, ERROR)\n- Final world state snapshot\n- Tool response payloads\n\n**Processing Pipeline:**\n1. Parse trace events chronologically\n2. Identify failure episodes (ERROR events)\n3. Detect recovery attempts (subsequent CALLs)\n4. Compare final state against expected state\n5. Compute normalized rates\n\n### Normalization\n\nAll behavioral metrics are normalized to rates (per 100 calls/actions) to enable fair comparison across:\n- Different scenario complexities\n- Different tool call volumes\n- Different trial lengths\n\n**Why Normalize:**\n- Raw counts favor agents that make fewer calls\n- Rates reveal true behavioral patterns\n- Enables cross-scenario comparison\n\n### Use Cases\n\n1. **Debugging**: Identify specific failure modes\n2. **Improvement**: Target specific behavioral issues\n3. **Comparison**: Compare error handling strategies\n4. **Production Planning**: Estimate support burden\n\n### Limitations\n\n- Metrics are aggregate (hide individual episode details)\n- Binary classification (no severity weighting)\n- May miss subtle issues (e.g., wrong but valid actions)\n- Requires structured world state\n\n### Best Practices\n\nWhen analyzing behavioral metrics:\n1. Look at all metrics together (not in isolation)\n2. Consider context (high intensity = more expected failures)\n3. Compare across similar scenarios\n4. Track trends over time\n5. Investigate outliers (very high or very low values)'
),
(
    'comparison',
    'Model Comparison Methodology',
    E'## Model Comparison Methodology\n\n### Fair Comparison Framework\n\nARSBench ensures fair, reproducible comparisons through standardized protocols and deterministic execution.\n\n### Standardized Test Conditions\n\n**Identical Test Parameters:**\n- **Scenario Set**: All models tested on same scenarios (s001-s020)\n- **Fault Intensities**: Standard intensities (0%, 5%, 15%, 30%)\n- **Random Seeds**: Deterministic fault schedules (same seed = same faults)\n- **Trial Counts**: Minimum 3 trials per intensity (recommended: 5-8)\n- **Budgets**: Fixed limits (tool calls, tokens, time) prevent brute force\n\n**Controlled Variables:**\n- Initial world state (identical per scenario)\n- Success criteria (same oracle for all models)\n- Fault injection schedule (deterministic per seed)\n- Tool implementations (same codebase)\n\n### Deterministic Guarantees\n\n**Fault Schedule Determinism:**\n- Same scenario + seed + intensity = identical fault schedule\n- Faults injected at same tool calls, with same types\n- Enables exact reproducibility\n\n**State Determinism:**\n- Initial world state identical per scenario\n- Tool implementations deterministic (no randomness)\n- Only agent behavior varies\n\n**Evaluation Determinism:**\n- Success oracle is deterministic (state comparison)\n- Metrics computed identically for all models\n- No subjective evaluation\n\n### Comparison Metrics\n\n**Primary Ranking Metric: Resilience AUC**\n- Single scalar summarizing overall resilience\n- Normalized to [0, 1] for fair comparison\n- Higher = more resilient\n\n**Secondary Metrics:**\n- **Safe Success Rate**: Accounts for side effects\n- **Behavioral Metrics**: Error handling quality\n- **Per-Intensity Performance**: Detailed breakdown\n\n### Statistical Considerations\n\n**Variance Sources:**\n1. **LLM Stochasticity**: Even with same inputs, outputs vary\n2. **Trial Count**: Fewer trials = higher variance\n3. **Scenario Difficulty**: Some scenarios inherently harder\n\n**Confidence Intervals:**\n- Standard error computed when trials ≥ 3\n- Bootstrap confidence intervals possible with more trials\n- Report both point estimates and uncertainty\n\n**Significance Testing:**\n- Pairwise comparisons via t-tests (if assumptions met)\n- Effect sizes more informative than p-values\n- Consider practical significance, not just statistical\n\n### Ranking Methodology\n\n**Primary Ranking:**\n1. Sort by Resilience AUC (descending)\n2. Break ties with Safe Success Rate\n3. Further ties with behavioral metrics (lower duplicates/wasted retries)\n\n**Secondary Rankings:**\n- Per-scenario rankings (identify scenario-specific strengths)\n- Per-intensity rankings (identify stress tolerance)\n- Per-fault-type rankings (identify fault-specific handling)\n\n### Comparison Visualizations\n\n**Stress Curve Overlay:**\n- Multiple curves on same axes\n- Visual comparison of resilience\n- Gap analysis between models\n\n**Bar Charts:**\n- Side-by-side AUC comparison\n- Behavioral metrics comparison\n- Per-scenario breakdowns\n\n**Tables:**\n- Comprehensive metric comparison\n- Statistical summaries\n- Rank ordering\n\n### Limitations\n\n**What Comparisons Don''t Show:**\n- Efficiency (tokens, time, cost)\n- Latency (response time)\n- Context window requirements\n- Training data requirements\n- Deployment complexity\n\n**Fairness Considerations:**\n- All models tested on same scenarios (may favor some architectures)\n- Fixed budgets may disadvantage certain strategies\n- Binary success doesn''t capture partial credit\n- No credit for creative solutions\n\n### Best Practices\n\nWhen comparing models:\n1. **Use Multiple Metrics**: Don''t rely solely on AUC\n2. **Consider Context**: Production needs may differ from benchmark\n3. **Check Behavioral Metrics**: High AUC with high duplicates is problematic\n4. **Examine Per-Scenario**: Some models excel at specific scenarios\n5. **Report Uncertainty**: Include confidence intervals when possible\n6. **Document Conditions**: Note any deviations from standard protocol\n\n### Reproducibility Checklist\n\nFor reproducible comparisons:\n- ✅ Same scenario versions\n- ✅ Same fault intensities\n- ✅ Same seeds (or document seed ranges)\n- ✅ Same trial counts\n- ✅ Same budgets\n- ✅ Same tool implementations\n- ✅ Same evaluation oracle\n- ✅ Same ARSBench version\n\n### Reporting Standards\n\n**Minimum Information:**\n- Model name and version\n- Resilience AUC (with confidence interval if available)\n- Safe Success Rate\n- Number of trials per intensity\n- ARSBench version\n- Date of evaluation\n\n**Recommended Information:**\n- Behavioral metrics breakdown\n- Per-scenario performance\n- Failure mode analysis\n- Comparison to baseline models'
);

-- ============================================================================
-- UPDATED_AT TRIGGER
-- ============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_models_updated_at
    BEFORE UPDATE ON models
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_methodologies_updated_at
    BEFORE UPDATE ON methodologies
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- ROW LEVEL SECURITY (RLS)
-- Enable RLS but allow public read for dashboard
-- ============================================================================
ALTER TABLE models ENABLE ROW LEVEL SECURITY;
ALTER TABLE scenarios ENABLE ROW LEVEL SECURITY;
ALTER TABLE benchmark_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE run_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE metrics ENABLE ROW LEVEL SECURITY;
ALTER TABLE methodologies ENABLE ROW LEVEL SECURITY;

-- Public read policies
CREATE POLICY "Public read models" ON models FOR SELECT USING (true);
CREATE POLICY "Public read scenarios" ON scenarios FOR SELECT USING (true);
CREATE POLICY "Public read benchmark_runs" ON benchmark_runs FOR SELECT USING (true);
CREATE POLICY "Public read run_events" ON run_events FOR SELECT USING (true);
CREATE POLICY "Public read metrics" ON metrics FOR SELECT USING (true);
CREATE POLICY "Public read methodologies" ON methodologies FOR SELECT USING (true);

-- Service role can do everything (for API)
CREATE POLICY "Service write models" ON models FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write scenarios" ON scenarios FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write benchmark_runs" ON benchmark_runs FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write run_events" ON run_events FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write metrics" ON metrics FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write methodologies" ON methodologies FOR ALL USING (auth.role() = 'service_role');
