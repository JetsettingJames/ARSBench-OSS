-- ARSBench Database Migration
-- Migration: 005_add_batch_executions.sql
-- Adds batch_executions table and links benchmark_runs to batch executions

-- ============================================================================
-- BATCH EXECUTIONS TABLE
-- Groups related benchmark runs together (e.g., from a batch API call)
-- ============================================================================
CREATE TABLE IF NOT EXISTS batch_executions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID NOT NULL REFERENCES models(id) ON DELETE CASCADE,
    
    -- Configuration
    scenario_ids TEXT[] DEFAULT '{}',  -- List of scenario IDs in this batch
    intensities DECIMAL(4,3)[] DEFAULT '{}',  -- List of intensities tested
    trials_per_intensity INT NOT NULL DEFAULT 1,
    
    -- Progress tracking
    total_runs INT NOT NULL DEFAULT 0,
    completed_runs INT NOT NULL DEFAULT 0,
    failed_runs INT NOT NULL DEFAULT 0,
    
    -- Overall status (computed from runs)
    status TEXT NOT NULL DEFAULT 'pending',  -- pending, running, completed, failed, cancelled, partial
    
    -- Metadata
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    
    -- Constraints
    CHECK (completed_runs <= total_runs),
    CHECK (failed_runs <= total_runs)
);

-- Indexes for batch_executions
CREATE INDEX IF NOT EXISTS idx_batch_executions_model_id ON batch_executions(model_id);
CREATE INDEX IF NOT EXISTS idx_batch_executions_status ON batch_executions(status);
CREATE INDEX IF NOT EXISTS idx_batch_executions_created_at ON batch_executions(created_at DESC);

-- ============================================================================
-- ADD BATCH_EXECUTION_ID TO BENCHMARK_RUNS
-- Links individual runs to their batch execution
-- ============================================================================
ALTER TABLE benchmark_runs 
ADD COLUMN IF NOT EXISTS batch_execution_id UUID REFERENCES batch_executions(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_runs_batch_execution_id ON benchmark_runs(batch_execution_id);

-- ============================================================================
-- HELPER FUNCTION TO UPDATE BATCH EXECUTION STATUS
-- Automatically update batch execution status when runs change
-- ============================================================================
CREATE OR REPLACE FUNCTION update_batch_execution_status()
RETURNS TRIGGER AS $$
DECLARE
    batch_record RECORD;
    total INT;
    completed INT;
    failed INT;
    running INT;
    pending INT;
    cancelled INT;
    new_status TEXT;
BEGIN
    -- Get the batch execution ID (from NEW or OLD depending on operation)
    IF TG_OP = 'DELETE' THEN
        IF OLD.batch_execution_id IS NULL THEN
            RETURN OLD;
        END IF;
        
        -- Get counts for this batch
        SELECT 
            COUNT(*) as total_count,
            COUNT(*) FILTER (WHERE status = 'completed') as completed_count,
            COUNT(*) FILTER (WHERE status = 'failed') as failed_count,
            COUNT(*) FILTER (WHERE status = 'running') as running_count,
            COUNT(*) FILTER (WHERE status = 'pending') as pending_count,
            COUNT(*) FILTER (WHERE status = 'cancelled') as cancelled_count
        INTO total, completed, failed, running, pending, cancelled
        FROM benchmark_runs
        WHERE batch_execution_id = OLD.batch_execution_id
          AND id != OLD.id;  -- Exclude the deleted row
    ELSE
        IF NEW.batch_execution_id IS NULL THEN
            RETURN NEW;
        END IF;
        
        -- Get counts for this batch
        SELECT 
            COUNT(*) as total_count,
            COUNT(*) FILTER (WHERE status = 'completed') as completed_count,
            COUNT(*) FILTER (WHERE status = 'failed') as failed_count,
            COUNT(*) FILTER (WHERE status = 'running') as running_count,
            COUNT(*) FILTER (WHERE status = 'pending') as pending_count,
            COUNT(*) FILTER (WHERE status = 'cancelled') as cancelled_count
        INTO total, completed, failed, running, pending, cancelled
        FROM benchmark_runs
        WHERE batch_execution_id = NEW.batch_execution_id;
    END IF;
    
    -- Determine new batch status
    IF completed = total THEN
        new_status := 'completed';
    ELSIF failed > 0 AND (completed + failed) = total THEN
        new_status := 'partial';  -- Some succeeded, some failed
    ELSIF failed = total THEN
        new_status := 'failed';
    ELSIF running > 0 THEN
        new_status := 'running';
    ELSIF cancelled = total THEN
        new_status := 'cancelled';
    ELSE
        new_status := 'pending';
    END IF;
    
    -- Update batch execution
    IF TG_OP = 'DELETE' THEN
        UPDATE batch_executions
        SET 
            completed_runs = completed,
            failed_runs = failed,
            status = new_status,
            completed_at = CASE WHEN new_status IN ('completed', 'failed', 'partial') THEN NOW() ELSE NULL END
        WHERE id = OLD.batch_execution_id;
        
        RETURN OLD;
    ELSE
        UPDATE batch_executions
        SET 
            completed_runs = completed,
            failed_runs = failed,
            status = new_status,
            started_at = CASE WHEN running > 0 AND started_at IS NULL THEN NOW() ELSE started_at END,
            completed_at = CASE WHEN new_status IN ('completed', 'failed', 'partial') THEN NOW() ELSE NULL END
        WHERE id = NEW.batch_execution_id;
        
        RETURN NEW;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Trigger to update batch execution status when runs change
DROP TRIGGER IF EXISTS update_batch_on_run_change ON benchmark_runs;
CREATE TRIGGER update_batch_on_run_change
    AFTER INSERT OR UPDATE OF status OR DELETE ON benchmark_runs
    FOR EACH ROW
    EXECUTE FUNCTION update_batch_execution_status();

-- ============================================================================
-- ROW LEVEL SECURITY
-- ============================================================================
ALTER TABLE batch_executions ENABLE ROW LEVEL SECURITY;

-- Public read policy
CREATE POLICY "Public read batch_executions" ON batch_executions FOR SELECT USING (true);

-- Service role can do everything (for API)
CREATE POLICY "Service write batch_executions" ON batch_executions FOR ALL USING (auth.role() = 'service_role');
