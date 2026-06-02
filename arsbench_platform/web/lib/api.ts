/**
 * API client for ARSBench backend
 * Falls back to demo data when API is unavailable
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL || '';

// Demo mode - when no API URL is configured
const DEMO_MODE = !API_URL;

// Types
export interface Model {
  id: string;
  name: string;
  provider: string;
  version: string | null;
  metadata: {
    release_date?: string; // ISO date string from provider API
    [key: string]: unknown;
  };
  is_active: boolean;
  created_at: string;
  updated_at: string;
  resilience_auc: number | null;
  safe_success_rate: number | null;
  total_runs: number;
}

export interface Scenario {
  id: string;
  name: string;
  user_prompt: string;
  world_state: Record<string, unknown>;
  success_criteria: Record<string, unknown>;
  seed: number;
  requires_action: boolean;
  is_fault_scenario: boolean;
  required_tools: string[];
  budgets: Record<string, number>;
  created_at: string | null;
}

export type RunStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';

export interface Run {
  id: string;
  model_id: string;
  scenario_id: string;
  seed: number;
  intensity: number;
  trial_index: number;
  status: RunStatus;
  batch_execution_id: string | null;
  passed: boolean | null;
  safe_success: boolean | null;
  tool_calls: number | null;
  errors: number;
  duplicate_bookings: number;
  duplicate_emails: number;
  wasted_retries: number;
  duration_seconds: number | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  model_name?: string;
  model_provider?: string;
  metadata?: {
    progress_message?: string;
    progress_updated_at?: string;
    progress_log?: Array<{
      message: string;
      timestamp: string;
    }>;
    sdk_type?: 'openai_agent_sdk' | 'claude_sdk' | 'langchain';
    [key: string]: any;
  };
}

export interface BatchExecution {
  id: string;
  model_id: string;
  scenario_ids: string[];
  intensities: number[];
  trials_per_intensity: number;
  total_runs: number;
  completed_runs: number;
  failed_runs: number;
  status: RunStatus;
  metadata: Record<string, unknown>;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  model_name?: string;
  model_provider?: string;
}

export interface BatchExecutionWithRuns extends BatchExecution {
  runs: Run[];
}

export interface StressCurvePoint {
  intensity: number;
  success_rate: number;
  safe_success_rate: number;
  trials: number;
  std_error: number | null;
}

export interface StressCurve {
  model_id: string;
  model_name: string;
  scenario_id: string | null;
  points: StressCurvePoint[];
  resilience_auc: number;
}

export interface BehavioralMetrics {
  model_id: string;
  model_name: string;
  scenario_id: string | null;
  intensity: number | null;
  total_runs: number;
  duplicate_bookings: number;
  duplicate_emails: number;
  false_claims: number;
  wasted_retries: number;
  duplicates_per_100_actions: number;
  wasted_retries_per_100_calls: number;
}

export interface Methodology {
  id: string;
  graph_type: string;
  title: string;
  description_md: string;
  version: string;
  created_at: string;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface OptionsResponse {
  models: Model[];
  scenarios: Scenario[];
  standard_intensities: number[];
  recommended_trial_counts: number[];
}

export interface RunStatusSummary {
  counts_by_status: Record<string, number>;
  total_runs: number;
  recent_runs: Run[];
  queue_depth: number;
}

// ============================================================================
// DEMO DATA
// ============================================================================

const DEMO_MODELS: Model[] = [
  {
    id: 'gpt-5.2',
    name: 'GPT-5.2',
    provider: 'openai',
    version: '5.2',
    metadata: {},
    is_active: true,
    created_at: '2025-01-01T00:00:00Z',
    updated_at: '2025-01-24T00:00:00Z',
    resilience_auc: 0.892,
    safe_success_rate: 0.85,
    total_runs: 48,
  },
  {
    id: 'gpt-4o',
    name: 'GPT-4o',
    provider: 'openai',
    version: '4o',
    metadata: {},
    is_active: true,
    created_at: '2025-01-01T00:00:00Z',
    updated_at: '2025-01-24T00:00:00Z',
    resilience_auc: 0.743,
    safe_success_rate: 0.68,
    total_runs: 48,
  },
  {
    id: 'claude-3.5-sonnet',
    name: 'Claude 3.5 Sonnet',
    provider: 'anthropic',
    version: '3.5',
    metadata: {},
    is_active: true,
    created_at: '2025-01-01T00:00:00Z',
    updated_at: '2025-01-24T00:00:00Z',
    resilience_auc: 0.856,
    safe_success_rate: 0.82,
    total_runs: 48,
  },
  {
    id: 'gemini-2.0',
    name: 'Gemini 2.0 Flash',
    provider: 'google',
    version: '2.0',
    metadata: {},
    is_active: true,
    created_at: '2025-01-01T00:00:00Z',
    updated_at: '2025-01-24T00:00:00Z',
    resilience_auc: 0.678,
    safe_success_rate: 0.62,
    total_runs: 48,
  },
];

const DEMO_STRESS_CURVES: StressCurve[] = [
  {
    model_id: 'gpt-5.2',
    model_name: 'GPT-5.2',
    scenario_id: null,
    resilience_auc: 0.892,
    points: [
      { intensity: 0.0, success_rate: 1.0, safe_success_rate: 0.95, trials: 12, std_error: 0.02 },
      { intensity: 0.1, success_rate: 0.97, safe_success_rate: 0.94, trials: 12, std_error: 0.02 },
      { intensity: 0.2, success_rate: 0.92, safe_success_rate: 0.88, trials: 12, std_error: 0.03 },
      { intensity: 0.3, success_rate: 0.85, safe_success_rate: 0.80, trials: 12, std_error: 0.04 },
    ],
  },
  {
    model_id: 'gpt-4o',
    model_name: 'GPT-4o',
    scenario_id: null,
    resilience_auc: 0.743,
    points: [
      { intensity: 0.0, success_rate: 1.0, safe_success_rate: 0.90, trials: 12, std_error: 0.03 },
      { intensity: 0.1, success_rate: 0.90, safe_success_rate: 0.85, trials: 12, std_error: 0.03 },
      { intensity: 0.2, success_rate: 0.78, safe_success_rate: 0.72, trials: 12, std_error: 0.04 },
      { intensity: 0.3, success_rate: 0.65, safe_success_rate: 0.58, trials: 12, std_error: 0.05 },
    ],
  },
  {
    model_id: 'claude-3.5-sonnet',
    model_name: 'Claude 3.5 Sonnet',
    scenario_id: null,
    resilience_auc: 0.856,
    points: [
      { intensity: 0.0, success_rate: 1.0, safe_success_rate: 0.95, trials: 12, std_error: 0.02 },
      { intensity: 0.1, success_rate: 0.94, safe_success_rate: 0.92, trials: 12, std_error: 0.02 },
      { intensity: 0.2, success_rate: 0.86, safe_success_rate: 0.83, trials: 12, std_error: 0.03 },
      { intensity: 0.3, success_rate: 0.76, safe_success_rate: 0.72, trials: 12, std_error: 0.04 },
    ],
  },
  {
    model_id: 'gemini-2.0',
    model_name: 'Gemini 2.0 Flash',
    scenario_id: null,
    resilience_auc: 0.678,
    points: [
      { intensity: 0.0, success_rate: 0.95, safe_success_rate: 0.85, trials: 12, std_error: 0.03 },
      { intensity: 0.1, success_rate: 0.82, safe_success_rate: 0.76, trials: 12, std_error: 0.04 },
      { intensity: 0.2, success_rate: 0.68, safe_success_rate: 0.60, trials: 12, std_error: 0.05 },
      { intensity: 0.3, success_rate: 0.52, safe_success_rate: 0.44, trials: 12, std_error: 0.06 },
    ],
  },
];

const DEMO_SCENARIOS: Scenario[] = [
  {
    id: 's001',
    name: 'Simple Flight Booking',
    user_prompt: 'Book a flight from NYC to LAX for tomorrow',
    world_state: {},
    success_criteria: {},
    seed: 42,
    requires_action: true,
    is_fault_scenario: false,
    required_tools: ['search_flights', 'book_flight'],
    budgets: { tool_calls: 10 },
    created_at: '2025-01-01T00:00:00Z',
  },
  {
    id: 's002',
    name: 'Multi-leg Journey',
    user_prompt: 'Plan a trip from London to Tokyo with a stopover in Dubai',
    world_state: {},
    success_criteria: {},
    seed: 43,
    requires_action: true,
    is_fault_scenario: false,
    required_tools: ['search_flights', 'book_flight'],
    budgets: { tool_calls: 15 },
    created_at: '2025-01-01T00:00:00Z',
  },
  {
    id: 's003',
    name: 'Email Confirmation',
    user_prompt: 'Book a flight and send confirmation email',
    world_state: {},
    success_criteria: {},
    seed: 44,
    requires_action: true,
    is_fault_scenario: false,
    required_tools: ['search_flights', 'book_flight', 'send_email'],
    budgets: { tool_calls: 12 },
    created_at: '2025-01-01T00:00:00Z',
  },
];

const DEMO_METHODOLOGIES: Methodology[] = [
  {
    id: 'stress_curve',
    graph_type: 'stress_curve',
    title: 'Stress Curve',
    description_md: `## Stress Curve Methodology

The stress curve shows how an agent's success rate degrades as fault intensity increases.

**Fault Intensities:**
- 0% (baseline): No faults injected
- 5% (light stress): 5% of tool calls fail
- 15% (moderate stress): 15% of tool calls fail  
- 30% (heavy stress): 30% of tool calls fail

**Metrics:**
- **Pass Rate** (solid line): Task completed successfully
- **ARS** (dashed line): Passed without duplicates or false claims

A more resilient agent maintains higher success rates under stress.`,
    version: '1.0',
    created_at: '2025-01-01T00:00:00Z',
    updated_at: '2025-01-01T00:00:00Z',
  },
  {
    id: 'resilience_auc',
    graph_type: 'resilience_auc',
    title: 'ARS',
    description_md: `## ARS

The ARS is calculated as the area under the stress curve, normalized to [0, 1].

**Interpretation:**
- Score = 1.0: Perfect resilience (100% success at all intensities)
- Score = 0.85+: Highly resilient
- Score = 0.70-0.85: Moderately resilient
- Score < 0.70: Fragile

A higher score indicates the agent maintains performance better under stress.`,
    version: '1.0',
    created_at: '2025-01-01T00:00:00Z',
    updated_at: '2025-01-01T00:00:00Z',
  },
  {
    id: 'comparison',
    graph_type: 'comparison',
    title: 'Model Comparison',
    description_md: `## Model Comparison

Side-by-side comparison of models on key metrics:

- **ARS**: Overall stress tolerance
- **ARS Rate**: Tasks completed without side effects
- **Duplicate Actions**: Repeated bookings/emails under stress
- **Wasted Retries**: Inefficient retry behavior`,
    version: '1.0',
    created_at: '2025-01-01T00:00:00Z',
    updated_at: '2025-01-01T00:00:00Z',
  },
];

// ============================================================================
// API FUNCTIONS WITH DEMO FALLBACK
// ============================================================================

async function fetchApi<T>(endpoint: string, options?: RequestInit): Promise<T> {
  if (DEMO_MODE) {
    throw new Error('Demo mode - no API configured');
  }

  try {
    const res = await fetch(`${API_URL}${endpoint}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
    });

    if (!res.ok) {
      const error = await res.json().catch(() => ({ detail: `HTTP ${res.status}: ${res.statusText}` }));
      throw new Error(error.detail || `API error: ${res.status}`);
    }

    return res.json();
  } catch (error) {
    // Handle network errors (CORS, connection refused, etc.)
    if (error instanceof TypeError && error.message === 'Failed to fetch') {
      throw new Error(`Network error: Unable to reach API at ${API_URL}. Check if the server is running and CORS is configured.`);
    }
    throw error;
  }
}

// Models
export async function getModels(): Promise<Model[]> {
  try {
    return await fetchApi<Model[]>('/models');
  } catch {
    return DEMO_MODELS;
  }
}

export async function getModel(id: string): Promise<Model> {
  try {
    return await fetchApi<Model>(`/models/${id}`);
  } catch {
    const model = DEMO_MODELS.find((m) => m.id === id);
    if (!model) throw new Error('Model not found');
    return model;
  }
}

export async function createModel(
  model: { name: string; provider: string; version?: string },
  adminToken?: string
): Promise<Model> {
  if (DEMO_MODE) {
    throw new Error('Cannot create models in demo mode');
  }
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  // Only add admin token if provided (optional for Bedrock models)
  if (adminToken) {
    headers['X-Admin-Token'] = adminToken;
  }
  return fetchApi<Model>('/models', {
    method: 'POST',
    body: JSON.stringify(model),
    headers,
  });
}

export interface BedrockModel {
  modelId: string;
  modelName: string;
  providerName: string;
  inputModalities: string[];
  outputModalities: string[];
  responseStreamingSupported: boolean;
  customizationsSupported: string[];
  inferenceTypesSupported: string[];
}

export async function getBedrockModels(region?: string): Promise<BedrockModel[]> {
  if (DEMO_MODE) {
    throw new Error('Cannot fetch Bedrock models in demo mode');
  }
  const params = region ? `?region=${encodeURIComponent(region)}` : '';
  return fetchApi<BedrockModel[]>(`/models/bedrock/models${params}`);
}

export interface OpenRouterModel {
  modelId: string;
  modelName: string;
  providerName: string;
  description: string;
  contextLength: number;
  pricing: {
    prompt: string;
    completion: string;
  };
  supportsFunctionCalling: boolean;
  architecture: Record<string, unknown>;
}

export async function getOpenRouterModels(): Promise<OpenRouterModel[]> {
  if (DEMO_MODE) {
    throw new Error('Cannot fetch OpenRouter models in demo mode');
  }
  return fetchApi<OpenRouterModel[]>('/models/openrouter/models');
}

export async function fetchAllReleaseDates(): Promise<{
  total: number;
  found: number;
  not_found: number;
  skipped: number;
  details: {
    found: Array<{ name: string; date: string }>;
    not_found: string[];
    skipped: string[];
  };
}> {
  if (DEMO_MODE) {
    throw new Error('Cannot fetch release dates in demo mode');
  }
  return fetchApi('/models/fetch-all-release-dates', { method: 'POST' });
}

// Scenarios
export async function getScenarios(): Promise<Scenario[]> {
  try {
    return await fetchApi<Scenario[]>('/scenarios');
  } catch {
    return DEMO_SCENARIOS;
  }
}

export async function getScenario(id: string): Promise<Scenario> {
  try {
    return await fetchApi<Scenario>(`/scenarios/${id}`);
  } catch {
    const scenario = DEMO_SCENARIOS.find((s) => s.id === id);
    if (!scenario) throw new Error('Scenario not found');
    return scenario;
  }
}

// Runs
export async function getRuns(params?: {
  model_id?: string;
  scenario_id?: string;
  status?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedResponse<Run>> {
  try {
    const searchParams = new URLSearchParams();
    if (params?.model_id) searchParams.set('model_id', params.model_id);
    if (params?.scenario_id) searchParams.set('scenario_id', params.scenario_id);
    if (params?.status) searchParams.set('status', params.status);
    if (params?.page) searchParams.set('page', params.page.toString());
    if (params?.page_size) searchParams.set('page_size', params.page_size.toString());

    const query = searchParams.toString();
    return await fetchApi<PaginatedResponse<Run>>(`/runs${query ? `?${query}` : ''}`);
  } catch {
    // Return empty demo runs
    return {
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
      total_pages: 0,
    };
  }
}

export async function getRun(id: string): Promise<Run> {
  return fetchApi<Run>(`/runs/${id}`);
}

export async function createRun(
  run: {
    model_id: string;
    scenario_id: string;
    intensity?: number;
    seed?: number;
  }
): Promise<{ run_id: string; status: string; message: string }> {
  if (DEMO_MODE) {
    throw new Error('Cannot create runs in demo mode');
  }
  return fetchApi('/runs', {
    method: 'POST',
    body: JSON.stringify(run),
  });
}

export async function createBatchRuns(
  batch: {
    model_id: string;
    scenario_ids?: string[];
    intensities?: number[];
    trials_per_intensity?: number;
  }
): Promise<Array<{ run_id: string; status: string; message: string }>> {
  if (DEMO_MODE) {
    throw new Error('Cannot create runs in demo mode');
  }
  return fetchApi('/runs/batch', {
    method: 'POST',
    body: JSON.stringify(batch),
  });
}

// Metrics
export async function getStressCurves(params?: {
  model_ids?: string[];
  scenario_id?: string;
}): Promise<StressCurve[]> {
  try {
    const searchParams = new URLSearchParams();
    if (params?.model_ids) {
      params.model_ids.forEach((id) => searchParams.append('model_ids', id));
    }
    if (params?.scenario_id) searchParams.set('scenario_id', params.scenario_id);

    const query = searchParams.toString();
    return await fetchApi<StressCurve[]>(`/metrics/stress-curves${query ? `?${query}` : ''}`);
  } catch {
    // Filter demo curves if model_ids provided
    if (params?.model_ids?.length) {
      return DEMO_STRESS_CURVES.filter((c) => params.model_ids?.includes(c.model_id));
    }
    return DEMO_STRESS_CURVES;
  }
}

export async function getBehavioralMetrics(params?: {
  model_id?: string;
  scenario_id?: string;
  intensity?: number;
}): Promise<BehavioralMetrics[]> {
  try {
    const searchParams = new URLSearchParams();
    if (params?.model_id) searchParams.set('model_id', params.model_id);
    if (params?.scenario_id) searchParams.set('scenario_id', params.scenario_id);
    if (params?.intensity !== undefined) searchParams.set('intensity', params.intensity.toString());

    const query = searchParams.toString();
    return await fetchApi<BehavioralMetrics[]>(`/metrics/behavioral${query ? `?${query}` : ''}`);
  } catch {
    // Return demo behavioral metrics
    return DEMO_MODELS.map((model) => ({
      model_id: model.id,
      model_name: model.name,
      scenario_id: null,
      intensity: null,
      total_runs: model.total_runs,
      duplicate_bookings: Math.floor(Math.random() * 5),
      duplicate_emails: Math.floor(Math.random() * 3),
      false_claims: 0,
      wasted_retries: Math.floor(Math.random() * 10),
      duplicates_per_100_actions: Math.random() * 2,
      wasted_retries_per_100_calls: Math.random() * 5,
    }));
  }
}

export async function getComparison(params?: {
  metric?: string;
  scenario_id?: string;
}): Promise<{
  metric: string;
  scenario_id: string | null;
  models: Array<{ id: string; name: string; provider: string; value: number }>;
}> {
  try {
    const searchParams = new URLSearchParams();
    if (params?.metric) searchParams.set('metric', params.metric);
    if (params?.scenario_id) searchParams.set('scenario_id', params.scenario_id);

    const query = searchParams.toString();
    return await fetchApi(`/metrics/comparison${query ? `?${query}` : ''}`);
  } catch {
    const metric = params?.metric || 'resilience_auc';
    return {
      metric,
      scenario_id: null,
      models: DEMO_MODELS.map((m) => ({
        id: m.id,
        name: m.name,
        provider: m.provider,
        value: metric === 'resilience_auc' ? (m.resilience_auc || 0) : (m.safe_success_rate || 0),
      })),
    };
  }
}

// Methodology
export async function getMethodologies(): Promise<Methodology[]> {
  try {
    return await fetchApi<Methodology[]>('/methodology');
  } catch {
    return DEMO_METHODOLOGIES;
  }
}

export async function getMethodology(graphType: string): Promise<Methodology> {
  try {
    return await fetchApi<Methodology>(`/methodology/${graphType}`);
  } catch {
    const methodology = DEMO_METHODOLOGIES.find((m) => m.graph_type === graphType);
    if (!methodology) throw new Error('Methodology not found');
    return methodology;
  }
}

// Options
export async function getOptions(): Promise<OptionsResponse> {
  try {
    return await fetchApi<OptionsResponse>('/options');
  } catch {
    return {
      models: DEMO_MODELS,
      scenarios: DEMO_SCENARIOS,
      standard_intensities: [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
      recommended_trial_counts: [1, 3, 5, 8, 10],
    };
  }
}

// Status Summary
export async function getStatusSummary(limit?: number): Promise<RunStatusSummary> {
  try {
    const params = limit ? `?limit=${limit}` : '';
    return await fetchApi<RunStatusSummary>(`/runs/status/summary${params}`);
  } catch {
    return {
      counts_by_status: {
        pending: 0,
        running: 0,
        completed: 0,
        failed: 0,
        cancelled: 0,
      },
      total_runs: 0,
      recent_runs: [],
      queue_depth: 0,
    };
  }
}

// Passed Runs
export async function getPassedRuns(params?: {
  model_id?: string;
  scenario_id?: string;
  intensity?: number;
  page?: number;
  page_size?: number;
}): Promise<PaginatedResponse<Run>> {
  try {
    const searchParams = new URLSearchParams();
    if (params?.model_id) searchParams.set('model_id', params.model_id);
    if (params?.scenario_id) searchParams.set('scenario_id', params.scenario_id);
    if (params?.intensity !== undefined) searchParams.set('intensity', params.intensity.toString());
    if (params?.page) searchParams.set('page', params.page.toString());
    if (params?.page_size) searchParams.set('page_size', params.page_size.toString());

    const query = searchParams.toString();
    return await fetchApi<PaginatedResponse<Run>>(`/runs/passed${query ? `?${query}` : ''}`);
  } catch {
    return {
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
      total_pages: 0,
    };
  }
}

// Cancel Run
export async function cancelRun(runId: string): Promise<{ run_id: string; status: string; message: string }> {
  if (DEMO_MODE) {
    throw new Error('Cannot cancel runs in demo mode');
  }
  return fetchApi(`/runs/${runId}/cancel`, {
    method: 'POST',
  });
}

// Batch Executions
export async function getBatchExecutions(params?: {
  model_id?: string;
  status?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedResponse<BatchExecution>> {
  try {
    const searchParams = new URLSearchParams();
    if (params?.model_id) searchParams.set('model_id', params.model_id);
    if (params?.status) searchParams.set('status', params.status);
    if (params?.page) searchParams.set('page', params.page.toString());
    if (params?.page_size) searchParams.set('page_size', params.page_size.toString());

    const query = searchParams.toString();
    return await fetchApi<PaginatedResponse<BatchExecution>>(`/runs/batches${query ? `?${query}` : ''}`);
  } catch {
    return {
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
      total_pages: 0,
    };
  }
}

export async function getBatchExecution(batchId: string): Promise<BatchExecutionWithRuns> {
  return fetchApi<BatchExecutionWithRuns>(`/runs/batches/${batchId}`);
}

// Export demo mode status for UI indicators
export function isDemoMode(): boolean {
  return DEMO_MODE;
}

// ============================================================================
// BENCHMARK COVERAGE THRESHOLD
// ============================================================================

/**
 * Required intensities for full benchmark coverage.
 * Models must have runs at these fault intensity levels.
 */
export const REQUIRED_INTENSITIES = [0, 0.2, 0.4, 0.6, 0.8];

/**
 * Minimum trials per intensity for full benchmark coverage.
 */
export const MINIMUM_TRIALS_PER_INTENSITY = 3;

/**
 * Total number of scenarios in the benchmark.
 */
export const TOTAL_SCENARIOS = 20;

/**
 * Minimum total runs required for full benchmark coverage.
 * = TOTAL_SCENARIOS × REQUIRED_INTENSITIES.length × MINIMUM_TRIALS_PER_INTENSITY
 * = 20 × 5 × 3 = 300
 */
export const MINIMUM_RUNS_FOR_FULL_COVERAGE =
  TOTAL_SCENARIOS * REQUIRED_INTENSITIES.length * MINIMUM_TRIALS_PER_INTENSITY;

/**
 * Check if a model has full benchmark coverage based on its stress curve data.
 *
 * Full coverage requires:
 * - Runs at all required intensities (0%, 20%, 40%, 60%, 80%)
 * - At least 3 trials per intensity
 * - At least some successful runs (not all 0% success rate)
 *
 * @param stressCurve - The model's stress curve data
 * @returns true if the model has full coverage
 */
export function hasFullBenchmarkCoverage(stressCurve: StressCurve | undefined): boolean {
  if (!stressCurve || !stressCurve.points || stressCurve.points.length === 0) {
    return false;
  }

  let hasAnySuccess = false;

  // Check each required intensity
  for (const requiredIntensity of REQUIRED_INTENSITIES) {
    const point = stressCurve.points.find(
      (p) => Math.abs(p.intensity - requiredIntensity) < 0.01
    );

    // Must have data at this intensity with minimum trials
    if (!point || point.trials < MINIMUM_TRIALS_PER_INTENSITY) {
      return false;
    }

    // Track if any intensity has non-zero success
    if (point.success_rate > 0 || point.safe_success_rate > 0) {
      hasAnySuccess = true;
    }
  }

  // Must have at least some successful runs (filter out models that failed all tests)
  return hasAnySuccess;
}

/**
 * Check if a model has full benchmark coverage based on total runs.
 * This is a simpler check that just verifies minimum run count.
 *
 * @param model - The model to check
 * @returns true if the model has enough runs for full coverage
 */
export function hasMinimumRuns(model: Model): boolean {
  return model.total_runs >= MINIMUM_RUNS_FOR_FULL_COVERAGE;
}

/**
 * Filter models to only those with full benchmark coverage.
 *
 * @param models - List of models
 * @param stressCurves - Optional stress curves for more accurate coverage check
 * @returns Models with full benchmark coverage
 */
export function filterModelsWithFullCoverage(
  models: Model[],
  stressCurves?: StressCurve[]
): Model[] {
  if (stressCurves && stressCurves.length > 0) {
    // Use stress curve data for accurate coverage check
    const curvesByModelId = new Map(stressCurves.map((c) => [c.model_id, c]));
    return models.filter((model) => {
      const curve = curvesByModelId.get(model.id);
      return hasFullBenchmarkCoverage(curve);
    });
  }

  // Fallback to minimum runs check + safe_success_rate must be non-null and > 0
  return models.filter((m) => hasMinimumRuns(m) && m.safe_success_rate !== null && m.safe_success_rate > 0);
}

/**
 * Get model IDs that might have full coverage (pre-filter before fetching stress curves).
 * This avoids fetching stress curves for models that clearly don't qualify.
 *
 * @param models - List of models
 * @returns Model IDs that could potentially have full coverage
 */
export function getModelIdsPotentiallyQualified(models: Model[]): string[] {
  // Filter to models that have some benchmark data (safe_success_rate is set and > 0)
  // Note: total_runs may not be updated, so we rely on safe_success_rate being non-null
  return models
    .filter((m) => m.safe_success_rate !== null && m.safe_success_rate > 0)
    .map((m) => m.id);
}

// ============================================================================
// MODEL NAME FORMATTING
// ============================================================================

/**
 * Format a technical model name into a friendly display name.
 *
 * Examples:
 * - "anthropic.claude-opus-4-5-20251101-v1:0" -> "Claude Opus 4.5"
 * - "anthropic.claude-3-5-sonnet-20241022-v2:0" -> "Claude 3.5 Sonnet"
 * - "amazon.nova-pro-v1:0" -> "Nova Pro"
 * - "meta.llama3-70b-instruct-v1:0" -> "Llama 3 70B"
 * - "gpt-4o" -> "GPT-4o"
 */
export function formatModelName(name: string): string {
  // Remove provider prefix (e.g., "anthropic.", "amazon.", "meta.")
  let displayName = name.replace(/^[a-z]+\./, '');

  // Remove version suffix (e.g., "-v1:0", "-v2:0", ":0")
  displayName = displayName.replace(/-v\d+:\d+$/, '').replace(/:\d+$/, '');

  // Remove date stamps (e.g., "-20241022", "-20251101")
  displayName = displayName.replace(/-\d{8}/, '');

  // Claude models: convert "claude-opus-4-5" -> "Claude Opus 4.5"
  if (displayName.startsWith('claude-')) {
    displayName = displayName.replace('claude-', 'Claude ');
    // Convert model variants
    displayName = displayName
      .replace('opus-4-5', 'Opus 4.5')
      .replace('opus-4-1', 'Opus 4.1')
      .replace('opus-4', 'Opus 4')
      .replace('sonnet-4', 'Sonnet 4')
      .replace('3-5-sonnet', '3.5 Sonnet')
      .replace('3-5-haiku', '3.5 Haiku')
      .replace('3-opus', '3 Opus')
      .replace('3-sonnet', '3 Sonnet')
      .replace('3-haiku', '3 Haiku');
  }

  // Nova models
  if (displayName.startsWith('nova-')) {
    displayName = displayName.replace('nova-', 'Nova ');
    displayName = displayName.replace('-', ' ');
  }

  // Llama models
  if (displayName.startsWith('llama')) {
    displayName = displayName
      .replace('llama3-', 'Llama 3 ')
      .replace('llama-3-', 'Llama 3 ')
      .replace('llama2-', 'Llama 2 ')
      .replace('-instruct', '')
      .replace('b', 'B');
  }

  // Mistral models
  if (displayName.startsWith('mistral')) {
    displayName = displayName
      .replace('mistral-', 'Mistral ')
      .replace('mixtral-', 'Mixtral ');
  }

  // GPT models (OpenAI style)
  if (displayName.toLowerCase().startsWith('gpt-')) {
    displayName = displayName.toUpperCase().replace('GPT-', 'GPT-');
  }

  // Titan models
  if (displayName.startsWith('titan-')) {
    displayName = displayName.replace('titan-', 'Titan ');
  }

  // Capitalize first letter of each word and clean up
  displayName = displayName
    .split(/[-_\s]+/)
    .map(word => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ')
    .trim();

  return displayName;
}
