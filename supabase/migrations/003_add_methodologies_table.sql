-- ARSBench - Add Methodologies Table
-- Migration: 003_add_methodologies_table.sql
-- Adds methodologies table for graph type documentation

-- ============================================================================
-- METHODOLOGIES TABLE
-- Per-graph methodology descriptions for UI documentation
-- ============================================================================
CREATE TABLE IF NOT EXISTS methodologies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    graph_type TEXT NOT NULL UNIQUE,  -- 'stress_curve', 'resilience_auc', 'safe_success', 'behavioral', 'comparison'
    title TEXT NOT NULL,
    description_md TEXT NOT NULL,
    version TEXT DEFAULT '1.0',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Index for methodologies
CREATE INDEX IF NOT EXISTS idx_methodologies_graph_type ON methodologies(graph_type);

-- Apply updated_at trigger
CREATE TRIGGER update_methodologies_updated_at
    BEFORE UPDATE ON methodologies
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Enable RLS
ALTER TABLE methodologies ENABLE ROW LEVEL SECURITY;

-- Public read policy
CREATE POLICY "Public read methodologies" ON methodologies FOR SELECT USING (true);

-- Service role can do everything (for API)
CREATE POLICY "Service write methodologies" ON methodologies FOR ALL USING (auth.role() = 'service_role');
