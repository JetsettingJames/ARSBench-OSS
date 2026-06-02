-- ARSBench Database Migration
-- Migration: 004_add_metrics_table.sql
-- Adds the metrics table for storing aggregated metrics per model

-- ============================================================================
-- METRICS TABLE
-- Aggregated metrics per model (and optionally per scenario)
-- ============================================================================
CREATE TABLE IF NOT EXISTS metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID NOT NULL REFERENCES models(id) ON DELETE CASCADE,
    scenario_id TEXT REFERENCES scenarios(id) ON DELETE CASCADE,  -- NULL for aggregate across all scenarios
    metric_type TEXT NOT NULL,  -- 'resilience_auc', 'aggregate', 'stress_curve', etc.
    metric_data JSONB NOT NULL DEFAULT '{}',  -- Flexible storage for different metric types
    computed_at TIMESTAMPTZ DEFAULT NOW(),
    
    -- Unique constraint to prevent duplicate metrics
    UNIQUE(model_id, scenario_id, metric_type)
);

-- Indexes for metrics
CREATE INDEX IF NOT EXISTS idx_metrics_model_id ON metrics(model_id);
CREATE INDEX IF NOT EXISTS idx_metrics_scenario_id ON metrics(scenario_id);
CREATE INDEX IF NOT EXISTS idx_metrics_metric_type ON metrics(metric_type);
CREATE INDEX IF NOT EXISTS idx_metrics_computed_at ON metrics(computed_at DESC);

-- ============================================================================
-- ROW LEVEL SECURITY
-- ============================================================================
ALTER TABLE metrics ENABLE ROW LEVEL SECURITY;

-- Public read policy
CREATE POLICY "Public read metrics" ON metrics FOR SELECT USING (true);

-- Service role can do everything (for API)
CREATE POLICY "Service write metrics" ON metrics FOR ALL USING (auth.role() = 'service_role');
