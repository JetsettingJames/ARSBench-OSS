'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Activity, Clock, CheckCircle2, XCircle, Loader2, Play, X as XIcon, Eye, AlertCircle, Plus, Search } from 'lucide-react';
import { StatusBadge } from '@/components/ui/StatusBadge';

// Format date consistently to avoid hydration mismatches
const formatDate = (dateString: string): string => {
  const date = new Date(dateString);
  return date.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
};
import {
  getBatchExecutions,
  getModels,
  getScenarios,
  getStatusSummary,
  getOptions,
  createRun,
  createBatchRuns,
  getBedrockModels,
  createModel,
  formatModelName,
  type BatchExecution,
  type Model,
  type Scenario,
  type RunStatusSummary,
  type OptionsResponse,
  type BedrockModel,
} from '@/lib/api';

export default function RunsPage() {
  // Data state
  const [batches, setBatches] = useState<BatchExecution[]>([]);
  const [models, setModels] = useState<Model[]>([]);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [statusSummary, setStatusSummary] = useState<RunStatusSummary | null>(null);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [isInitialLoad, setIsInitialLoad] = useState(true);

  // Filter state
  const [selectedModel, setSelectedModel] = useState<string>('');
  const [selectedStatus, setSelectedStatus] = useState<string>('');
  const [modelSearchQuery, setModelSearchQuery] = useState<string>('');
  const [selectedModelProvider, setSelectedModelProvider] = useState<string | null>(null);

  // Cancel functionality state (removed for now, can cancel individual runs in details page)
  const [cancelError, setCancelError] = useState<string | null>(null);

  // Modal state
  const [showRunModal, setShowRunModal] = useState(false);
  const [mode, setMode] = useState<'single' | 'batch'>('single');
  const [selectedModelId, setSelectedModelId] = useState<string>('');
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>('');
  const [intensity, setIntensity] = useState<number>(0.30);
  const [selectedIntensities, setSelectedIntensities] = useState<number[]>([0, 0.1, 0.2, 0.3]);
  const [trialsPerIntensity, setTrialsPerIntensity] = useState<number>(3);
  const [submitting, setSubmitting] = useState(false);
  const [submitResult, setSubmitResult] = useState<{ success: boolean; message: string } | null>(null);
  const [options, setOptions] = useState<OptionsResponse | null>(null);
  
  // Bedrock model selector state
  const [showBedrockModal, setShowBedrockModal] = useState(false);
  const [bedrockModels, setBedrockModels] = useState<BedrockModel[]>([]);
  const [bedrockLoading, setBedrockLoading] = useState(false);
  const [bedrockError, setBedrockError] = useState<string | null>(null);
  const [selectedProvider, setSelectedProvider] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [creatingModel, setCreatingModel] = useState(false);
  const [recentlyAddedModelId, setRecentlyAddedModelId] = useState<string | null>(null);

  const pageSize = 25;

  // Load filter options and modal options
  useEffect(() => {
    Promise.all([getModels(), getScenarios(), getOptions()])
      .then(([modelsData, scenariosData, optionsData]) => {
        setModels(modelsData);
        setScenarios(scenariosData);
        setOptions(optionsData);
        if (modelsData.length > 0) {
          setSelectedModelId(modelsData[0].id);
        }
        if (scenariosData.length > 0) {
          setSelectedScenarioId(scenariosData[0].id);
        }
        if (optionsData.standard_intensities) {
          setSelectedIntensities(optionsData.standard_intensities);
        }
      })
      .catch(console.error);
  }, []);

  // Load Bedrock models when modal opens
  const loadBedrockModels = async () => {
    setBedrockLoading(true);
    setBedrockError(null);
    try {
      const models = await getBedrockModels();
      setBedrockModels(models);
    } catch (error: any) {
      setBedrockError(error.message || 'Failed to load Bedrock models');
    } finally {
      setBedrockLoading(false);
    }
  };

  useEffect(() => {
    if (showBedrockModal) {
      // Refresh models list to ensure we have the latest state
      getModels().then(setModels).catch(console.error);
      loadBedrockModels();
    }
  }, [showBedrockModal]);

  // Ensure selectedModelId is valid when models change
  useEffect(() => {
    if (models.length > 0) {
      if (selectedModelId) {
        // Check if the selected model still exists
        const modelExists = models.some(m => m.id === selectedModelId);
        if (!modelExists) {
          // If selected model doesn't exist, select the first one
          setSelectedModelId(models[0].id);
        }
      } else {
        // If no model is selected but models exist, select the first one
        setSelectedModelId(models[0].id);
      }
    }
  }, [models, selectedModelId]);

  // Ensure recently added model is selected after models list updates
  useEffect(() => {
    if (recentlyAddedModelId && models.length > 0) {
      const modelExists = models.some(m => m.id === recentlyAddedModelId);
      if (modelExists && selectedModelId !== recentlyAddedModelId) {
        setSelectedModelId(recentlyAddedModelId);
      }
    }
  }, [models, recentlyAddedModelId, selectedModelId]);

  const handleCreateModel = async (bedrockModel: BedrockModel, selectImmediately = true) => {
    setCreatingModel(true);
    let newModel: Model | null = null;
    
    try {
      // Check if model already exists in current list
      const existingModel = (models || []).find(
        m => m.name.toLowerCase() === bedrockModel.modelId.toLowerCase()
      );
      
      if (existingModel) {
        // Model already exists, just select it
        if (selectImmediately) {
          setSelectedModelId(existingModel.id);
          setRecentlyAddedModelId(existingModel.id);
          setTimeout(() => setRecentlyAddedModelId(null), 3000);
          setShowBedrockModal(false);
        }
        setSubmitResult({ 
          success: true, 
          message: `Model ${bedrockModel.modelName} is already available and selected!` 
        });
        return existingModel;
      }

      // Try to create the model in the database
      // Note: This is required because runs need a model_id (UUID) from the database
      try {
        // Extract version from modelId (format: "model:version" or just "model")
        const versionPart = bedrockModel.modelId.includes(':') 
          ? bedrockModel.modelId.split(':')[1] 
          : undefined;
        
        newModel = await createModel(
          {
            name: bedrockModel.modelId,
            provider: bedrockModel.providerName.toLowerCase(),
            version: versionPart || undefined,
          },
          '' // No auth required for Bedrock models
        );

        // Refresh models list from API to ensure we have the latest data
        try {
          const refreshedModels = await getModels();
          setModels(refreshedModels);
        } catch (refreshError) {
          // If refresh fails, add the new model to the list manually (at the top)
          setModels(prev => [newModel!, ...prev]);
        }
        
        // Select the new model immediately after models list is updated
        if (selectImmediately) {
          setSelectedModelId(newModel.id);
          setRecentlyAddedModelId(newModel.id);
          // Clear the highlight after a delay
          setTimeout(() => setRecentlyAddedModelId(null), 3000);
          // Close Bedrock modal after successful add and select
          setShowBedrockModal(false);
        }
        
        // Show success message
        setSubmitResult({ 
          success: true, 
          message: `Model ${bedrockModel.modelName} added${selectImmediately ? ' and selected' : ''}!` 
        });
        
        return newModel;
      } catch (createError: any) {
        // Extract error message
        const errorMsg = createError.message || 'Unknown error';
        
        // Check if it's a true network error (connection refused, CORS, etc.)
        const isTrueNetworkError = errorMsg.includes('Network error') || 
                                   errorMsg.includes('Unable to reach API') ||
                                   errorMsg.includes('Failed to fetch') ||
                                   errorMsg.includes('CORS') ||
                                   (errorMsg.includes('fetch') && !errorMsg.includes('500'));
        
        // Always create a temp model so user can proceed
        const sanitizedId = bedrockModel.modelId.replace(/[^a-zA-Z0-9-]/g, '-');
        const tempModel: Model = {
          id: `temp-${sanitizedId}-${Date.now()}`,
          name: bedrockModel.modelId,
          provider: bedrockModel.providerName.toLowerCase(),
          version: bedrockModel.modelId.split(':')[1] || null,
          metadata: {},
          is_active: true,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
          resilience_auc: null,
          safe_success_rate: null,
          total_runs: 0,
        };
        
        // Add to local models list (at the top)
        setModels(prev => {
          const exists = prev.some(m => m.name.toLowerCase() === tempModel.name.toLowerCase());
          if (exists) {
            return prev;
          }
          return [tempModel, ...prev];
        });
        
        // Select the model
        if (selectImmediately) {
          setSelectedModelId(tempModel.id);
          setRecentlyAddedModelId(tempModel.id);
          setTimeout(() => setRecentlyAddedModelId(null), 3000);
          setShowBedrockModal(false);
        }
        
        // Show appropriate message based on error type
        if (isTrueNetworkError) {
          setSubmitResult({ 
            success: false, 
            message: `Model added locally. API unavailable - ensure server is running at http://localhost:8000. The model will be saved when you start a run.` 
          });
        } else {
          // API error (500, 400, etc.) - show the actual error
          setSubmitResult({ 
            success: false, 
            message: `Model added locally. Database error: ${errorMsg}. The model will be created when you start a run.` 
          });
        }
        
        return tempModel;
      }
    } catch (error: any) {
      // Final catch for any unexpected errors
      setSubmitResult({ 
        success: false, 
        message: `Error: ${error.message || 'Unknown error occurred'}` 
      });
      if (selectImmediately) {
        setShowBedrockModal(false);
      }
      return null;
    } finally {
      setCreatingModel(false);
    }
  };

  // Filter out models that already exist in the database
  const existingModelNames = new Set((models || []).map(m => m.name.toLowerCase()));
  const availableBedrockModels = (bedrockModels || []).filter(
    model => !existingModelNames.has(model.modelId.toLowerCase())
  );

  // Filter models by search query and provider
  const filteredBedrockModels = (availableBedrockModels || []).filter((model) => {
    // Provider filter
    if (selectedProvider && model.providerName !== selectedProvider) {
      return false;
    }
    
    // Search filter
    if (searchQuery.trim()) {
      const query = searchQuery.toLowerCase();
      const matchesName = model.modelName.toLowerCase().includes(query);
      const matchesId = model.modelId.toLowerCase().includes(query);
      const matchesProvider = model.providerName.toLowerCase().includes(query);
      return matchesName || matchesId || matchesProvider;
    }
    
    return true;
  });

  // Group filtered models by provider for display
  const groupedModels = filteredBedrockModels.reduce((acc, model) => {
    const provider = model.providerName;
    if (!acc[provider]) {
      acc[provider] = [];
    }
    acc[provider].push(model);
    return acc;
  }, {} as Record<string, BedrockModel[]>);

  const providers = Object.keys(
    (availableBedrockModels || []).reduce((acc, model) => {
      acc[model.providerName] = true;
      return acc;
    }, {} as Record<string, boolean>)
  ).sort();

  // Load status summary
  const loadStatusSummary = async () => {
    try {
      const data = await getStatusSummary(10);
      setStatusSummary(data);
    } catch (err) {
      console.error('Failed to load status summary:', err);
    }
  };

  // Load runs
  const loadBatches = async (isRefresh = false) => {
    // Only show loading spinner on initial load, not on refresh
    if (!isRefresh) {
      setLoading(true);
    }
    try {
      const data = await getBatchExecutions({
        model_id: selectedModel || undefined,
        status: selectedStatus || undefined,
        page,
        page_size: pageSize,
      });

      setBatches(data.items);
      setTotal(data.total);
    } catch (error) {
      console.error('Failed to load batch executions:', error);
    } finally {
      setLoading(false);
      setIsInitialLoad(false);
    }
  };

  // Initial load
  useEffect(() => {
    loadStatusSummary();
    loadBatches();
  }, [page, selectedModel, selectedStatus]);

  // Auto-refresh when there are active runs
  useEffect(() => {
    const hasActiveRuns = statusSummary && statusSummary.queue_depth > 0;
    
    if (!hasActiveRuns || isInitialLoad) return;

    const interval = setInterval(() => {
      loadStatusSummary();
      loadBatches(true); // Pass true to indicate this is a refresh, not initial load
    }, 5000); // Poll every 5 seconds

    return () => clearInterval(interval);
  }, [statusSummary?.queue_depth, isInitialLoad]);

  // Handle run submission
  const handleSubmitRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setSubmitResult(null);

    try {
      // Check if selected model is a temp model (starts with "temp-")
      let actualModelId = selectedModelId;
      const selectedModel = (models || []).find(m => m.id === selectedModelId);
      
      if (selectedModel && selectedModelId.startsWith('temp-')) {
        // Try to create the model in the database
        try {
          const createdModel = await createModel(
            {
              name: selectedModel.name,
              provider: selectedModel.provider,
              version: selectedModel.version || undefined,
            },
            ''
          );
          
          // Update models list
          const refreshedModels = await getModels();
          setModels(refreshedModels);
          
          // Use the real model ID
          actualModelId = createdModel.id;
          setSelectedModelId(createdModel.id);
          
          setSubmitResult({
            success: true,
            message: `Model created and ${mode === 'single' ? 'run' : 'batch'} queued!`,
          });
        } catch (createError: any) {
          setSubmitResult({
            success: false,
            message: `Failed to create model in database: ${createError.message}. Cannot start run without a saved model.`,
          });
          setSubmitting(false);
          return;
        }
      }
      
      if (mode === 'single') {
        const response = await createRun(
          {
            model_id: actualModelId,
            scenario_id: selectedScenarioId,
            intensity,
          }
        );
        setSubmitResult({
          success: true,
          message: `Benchmark queued! Run ID: ${response.run_id}`,
        });
      } else {
        const response = await createBatchRuns(
          {
            model_id: actualModelId,
            intensities: selectedIntensities,
            trials_per_intensity: trialsPerIntensity,
          }
        );
        setSubmitResult({
          success: true,
          message: `${response.length} benchmark runs queued!`,
        });
      }
      
      // Refresh data immediately and again after a short delay
      // This ensures the new run appears even if it fails quickly
      loadStatusSummary();
      loadBatches(true);
      setTimeout(() => {
        loadStatusSummary();
        loadBatches(true);
      }, 2000);
    } catch (error) {
      setSubmitResult({
        success: false,
        message: error instanceof Error ? error.message : 'Failed to start benchmark',
      });
    } finally {
      setSubmitting(false);
    }
  };

  const toggleIntensity = (value: number) => {
    setSelectedIntensities((prev) =>
      prev.includes(value) ? prev.filter((v) => v !== value) : [...prev, value].sort()
    );
  };

  const totalPages = Math.ceil(total / pageSize);
  const statusCounts = statusSummary?.counts_by_status || {};
  const hasActiveRuns = statusSummary && statusSummary.queue_depth > 0;

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-8">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="section-header">Benchmark Runs</h1>
            <p className="text-navy-600">
              Real-time dashboard for benchmark execution status and history.
            </p>
          </div>
          <Link
            href="/runs/new"
            className="inline-flex items-center justify-center px-4 py-2 bg-navy-800 text-white rounded-lg font-medium hover:bg-navy-700 transition-colors"
          >
            <Play className="h-4 w-4 mr-2" />
            Start New Run
          </Link>
        </div>
      </div>

      {/* Status Summary Cards */}
      {statusSummary && (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 sm:gap-4 mb-8">
          <div className="bg-white rounded-lg border border-navy-200 p-4">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-medium text-navy-600">Total</span>
              <Activity className="h-4 w-4 text-navy-400" />
            </div>
            <div className="text-2xl font-bold text-navy-900">
              {statusSummary.total_runs}
            </div>
          </div>

          <div className="bg-amber-50 rounded-lg border border-amber-200 p-4">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-medium text-amber-800">Pending</span>
              <Clock className="h-4 w-4 text-amber-600" />
            </div>
            <div className="text-2xl font-bold text-amber-900">
              {statusCounts.pending || 0}
            </div>
          </div>

          <div className="bg-blue-50 rounded-lg border border-blue-200 p-4">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-medium text-blue-800">Running</span>
              <Loader2 className="h-4 w-4 text-blue-600 animate-spin" />
            </div>
            <div className="text-2xl font-bold text-blue-900">
              {statusCounts.running || 0}
            </div>
          </div>

          <div className="bg-emerald-50 rounded-lg border border-emerald-200 p-4">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-medium text-emerald-800">Completed</span>
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            </div>
            <div className="text-2xl font-bold text-emerald-900">
              {statusCounts.completed || 0}
            </div>
          </div>

          <div className="bg-rose-50 rounded-lg border border-rose-200 p-4">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-medium text-rose-800">Failed</span>
              <XCircle className="h-4 w-4 text-rose-600" />
            </div>
            <div className="text-2xl font-bold text-rose-900">
              {statusCounts.failed || 0}
            </div>
          </div>

          <div className="bg-navy-100 rounded-lg border border-navy-200 p-4">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-medium text-navy-700">Queue</span>
              <Activity className="h-4 w-4 text-navy-500" />
            </div>
            <div className="text-2xl font-bold text-navy-900">
              {statusSummary.queue_depth}
            </div>
          </div>
        </div>
      )}

      {/* Auto-refresh indicator */}
      {hasActiveRuns && (
        <div className="mb-4 flex items-center justify-end text-sm text-navy-500" suppressHydrationWarning>
          <Loader2 className="h-3 w-3 mr-1 animate-spin" />
          Auto-refreshing every 5s
        </div>
      )}

      {/* Filters */}
      <div className="bg-white rounded-lg border border-navy-200 p-4 sm:p-6 mb-6">
        <div className="flex flex-col sm:flex-row flex-wrap gap-4">
          <div>
            <label className="block text-sm font-medium text-navy-700 mb-1">
              Model
            </label>
            <select
              value={selectedModel}
              onChange={(e) => {
                setSelectedModel(e.target.value);
                setPage(1);
              }}
              className="border border-navy-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-navy-500 focus:border-navy-500"
            >
              <option value="">All Models</option>
              {(models || []).map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy-700 mb-1">
              Status
            </label>
            <select
              value={selectedStatus}
              onChange={(e) => {
                setSelectedStatus(e.target.value);
                setPage(1);
              }}
              className="border border-navy-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-navy-500 focus:border-navy-500"
            >
              <option value="">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="running">Running</option>
              <option value="completed">Completed</option>
              <option value="failed">Failed</option>
              <option value="partial">Partial</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>
        </div>
      </div>

      {/* Error Message */}
      {cancelError && (
        <div className="mb-4 bg-rose-50 border border-rose-200 rounded-lg p-4 flex items-center justify-between">
          <span className="text-rose-800 text-sm">{cancelError}</span>
          <button
            onClick={() => setCancelError(null)}
            className="text-rose-600 hover:text-rose-800"
          >
            <XIcon className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Results count */}
      <div className="mb-4 text-sm text-navy-600">
        Showing {batches.length} of {total.toLocaleString()} batch executions
      </div>

      {/* Batch executions table */}
      <div className="bg-white rounded-lg border border-navy-200 overflow-hidden">
        <div className="table-wrapper">
          <table className="data-table">
            <thead className="bg-navy-50">
              <tr>
                <th>Batch ID</th>
                <th>Model</th>
                <th>Scenarios</th>
                <th>Intensities</th>
                <th>Total Runs</th>
                <th>Progress</th>
                <th>Status</th>
                <th>Date</th>
                <th className="text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={9} className="text-center py-8">
                    <div className="animate-pulse text-navy-500">Loading...</div>
                  </td>
                </tr>
              ) : batches.length === 0 ? (
                <tr>
                  <td colSpan={9} className="text-center py-8 text-navy-500">
                    No batch executions found matching filters
                  </td>
                </tr>
              ) : (
                batches.map((batch) => {
                  const progressPercentage = batch.total_runs > 0
                    ? Math.round((batch.completed_runs / batch.total_runs) * 100)
                    : 0;

                  return (
                    <tr key={batch.id}>
                      <td className="font-mono text-sm text-navy-600">
                        <span 
                          className="cursor-help" 
                          title={batch.id}
                        >
                          {batch.id.substring(0, 8)}...
                        </span>
                      </td>
                      <td className="font-medium">{formatModelName(batch.model_name || 'Unknown')}</td>
                      <td className="text-sm">
                        {batch.scenario_ids.length === 1
                          ? batch.scenario_ids[0]
                          : `${batch.scenario_ids.length} scenarios`}
                      </td>
                      <td className="text-sm font-mono">
                        {batch.intensities.length === 1
                          ? `${(batch.intensities[0] * 100).toFixed(0)}%`
                          : `${batch.intensities.length} levels`}
                      </td>
                      <td className="font-mono">{batch.total_runs}</td>
                      <td className="min-w-[150px]">
                        <div className="flex items-center gap-2">
                          <div className="flex-1 bg-navy-100 rounded-full h-2">
                            <div
                              className="bg-navy-600 h-2 rounded-full transition-all"
                              style={{ width: `${progressPercentage}%` }}
                            />
                          </div>
                          <span className="text-xs text-navy-600 font-mono whitespace-nowrap">
                            {batch.completed_runs}/{batch.total_runs}
                          </span>
                        </div>
                      </td>
                      <td>
                        <StatusBadge status={batch.status} />
                      </td>
                      <td className="text-navy-500" suppressHydrationWarning>
                        {formatDate(batch.created_at)}
                      </td>
                      <td className="text-right">
                        <Link
                          href={`/runs/batches/${batch.id}`}
                          className="inline-flex items-center px-3 py-1 text-xs font-medium text-navy-700 hover:text-navy-900 hover:bg-navy-100 rounded transition-colors"
                          title="View Details"
                        >
                          <Eye className="h-3 w-3 mr-1" />
                          View
                        </Link>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between mt-6">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="px-4 py-2 border border-navy-300 rounded-lg text-sm font-medium text-navy-700 hover:bg-navy-50 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Previous
          </button>
          <span className="text-sm text-navy-600">
            Page {page} of {totalPages}
          </span>
          <button
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="px-4 py-2 border border-navy-300 rounded-lg text-sm font-medium text-navy-700 hover:bg-navy-50 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Next
          </button>
        </div>
      )}

      {/* Run Benchmark Modal */}
      {showRunModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4 overflow-y-auto">
          <div className="bg-white rounded-lg shadow-xl max-w-6xl w-full my-8 max-h-[90vh] flex flex-col">
            <div className="p-6 border-b border-navy-200 flex items-center justify-between">
              <h2 className="text-xl font-serif font-semibold text-navy-900">
                Start New Benchmark Run
              </h2>
              <button
                onClick={() => {
                  setShowRunModal(false);
                  setModelSearchQuery('');
                  setSelectedModelProvider(null);
                }}
                className="text-navy-500 hover:text-navy-700"
              >
                <XIcon className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSubmitRun} className="flex-1 overflow-y-auto p-6">
              <div className="space-y-6">
                {/* Mode Selection */}
                <div>
                  <label className="block text-sm font-medium text-navy-700 mb-3">
                    Benchmark Mode
                  </label>
                  <div className="flex gap-3">
                    <button
                      type="button"
                      onClick={() => setMode('single')}
                      className={`flex-1 px-4 py-3 rounded-lg border text-sm font-medium transition-colors ${
                        mode === 'single'
                          ? 'bg-navy-800 text-white border-navy-800'
                          : 'bg-white text-navy-700 border-navy-300 hover:border-navy-500'
                      }`}
                    >
                      Single Run
                    </button>
                    <button
                      type="button"
                      onClick={() => setMode('batch')}
                      className={`flex-1 px-4 py-3 rounded-lg border text-sm font-medium transition-colors ${
                        mode === 'batch'
                          ? 'bg-navy-800 text-white border-navy-800'
                          : 'bg-white text-navy-700 border-navy-300 hover:border-navy-500'
                      }`}
                    >
                      Full Stress Test
                    </button>
                  </div>
                  <p className="text-sm text-navy-500 mt-2">
                    {mode === 'single'
                      ? 'Run a single scenario at one intensity'
                      : 'Run all scenarios at multiple intensities with multiple trials'}
                  </p>
                </div>

                {/* Two Column Layout */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  {/* Left Column */}
                  <div className="space-y-6">
                    {/* Model Selection */}
                    <div>
                <label className="block text-sm font-medium text-navy-700 mb-3">
                  Model
                </label>
                
                {/* Unified Model Selector */}
                <div className="space-y-3">
                  {/* Search and Filter Section */}
                  {models.length > 0 && (
                    <>
                      {/* Search Bar */}
                      <div className="relative">
                        <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-navy-400" />
                        <input
                          type="text"
                          placeholder="Search models..."
                          value={modelSearchQuery}
                          onChange={(e) => setModelSearchQuery(e.target.value)}
                          className="w-full pl-9 pr-3 py-2 border border-navy-300 rounded-lg focus:ring-2 focus:ring-navy-500 focus:border-navy-500 text-sm"
                        />
                      </div>

                      {/* Provider Filter */}
                      {(() => {
                        const providers = Array.from(new Set((models || []).map(m => m.provider))).sort();
                        if (providers.length > 1) {
                          return (
                            <div className="flex flex-wrap gap-2">
                              <button
                                type="button"
                                onClick={() => setSelectedModelProvider(null)}
                                className={`px-2.5 py-1 rounded-full text-xs font-medium transition-colors ${
                                  selectedModelProvider === null
                                    ? 'bg-navy-800 text-white'
                                    : 'bg-navy-100 text-navy-700 hover:bg-navy-200'
                                }`}
                              >
                                All
                              </button>
                              {providers.map((provider) => {
                                const providerCount = (models || []).filter(m => m.provider === provider).length;
                                return (
                                  <button
                                    key={provider}
                                    type="button"
                                    onClick={() => setSelectedModelProvider(provider)}
                                    className={`px-2.5 py-1 rounded-full text-xs font-medium transition-colors ${
                                      selectedModelProvider === provider
                                        ? 'bg-navy-800 text-white'
                                        : 'bg-navy-100 text-navy-700 hover:bg-navy-200'
                                    }`}
                                  >
                                    {provider} ({providerCount})
                                  </button>
                                );
                              })}
                            </div>
                          );
                        }
                        return null;
                      })()}
                    </>
                  )}

                  {/* Filtered Models List */}
                  {(() => {
                    // Filter models by search and provider
                    const filteredModels = (models || []).filter((model) => {
                      // Provider filter
                      if (selectedModelProvider && model.provider !== selectedModelProvider) {
                        return false;
                      }
                      
                      // Search filter
                      if (modelSearchQuery.trim()) {
                        const query = modelSearchQuery.toLowerCase();
                        const matchesName = model.name.toLowerCase().includes(query);
                        const matchesProvider = model.provider.toLowerCase().includes(query);
                        const matchesVersion = model.version?.toLowerCase().includes(query);
                        return matchesName || matchesProvider || matchesVersion;
                      }
                      
                      return true;
                    });

                    if (models.length === 0) {
                      return (
                        <div className="border border-navy-200 rounded-lg p-4 text-center text-navy-500 bg-navy-50">
                          <p className="text-sm">No models available. Add a Bedrock model to get started.</p>
                        </div>
                      );
                    }

                    if (filteredModels.length === 0) {
                      return (
                        <div className="border border-navy-200 rounded-lg p-4 text-center text-navy-500 bg-navy-50">
                          <p className="text-sm">No models match your search.</p>
                        </div>
                      );
                    }

                    return (
                      <>
                        {/* Results Count */}
                        {filteredModels.length < models.length && (
                          <div className="text-xs text-navy-500">
                            Showing {filteredModels.length} of {models.length} models
                          </div>
                        )}

                        {/* Models List */}
                        <div className="border border-navy-300 rounded-lg divide-y divide-navy-200 max-h-64 overflow-y-auto">
                          {filteredModels.map((model) => {
                            const isSelected = selectedModelId === model.id;
                            const isRecentlyAdded = recentlyAddedModelId === model.id;
                            return (
                              <button
                                key={model.id}
                                type="button"
                                onClick={() => {
                                  setSelectedModelId(model.id);
                                  setRecentlyAddedModelId(null);
                                }}
                                className={`w-full px-4 py-3 text-left transition-all ${
                                  isSelected
                                    ? 'bg-navy-800 text-white'
                                    : isRecentlyAdded
                                    ? 'bg-emerald-50 border-l-4 border-emerald-400'
                                    : 'bg-white text-navy-700 hover:bg-navy-50'
                                }`}
                              >
                                <div className="flex items-center justify-between">
                                  <div className="flex-1 min-w-0">
                                    <div className="flex items-center gap-2">
                                      <div className="font-medium truncate">{formatModelName(model.name)}</div>
                                      <span className={`inline-flex items-center px-2 py-0.5 text-xs rounded-full font-medium flex-shrink-0 ${
                                        isSelected
                                          ? 'bg-navy-700 text-navy-100'
                                          : 'bg-navy-100 text-navy-700'
                                      }`}>
                                        {model.provider}
                                      </span>
                                      {isRecentlyAdded && !isSelected && (
                                        <span className="inline-flex items-center gap-1 px-2 py-0.5 bg-emerald-600 text-white text-xs rounded-full flex-shrink-0">
                                          New
                                        </span>
                                      )}
                                    </div>
                                    <div className={`text-xs mt-0.5 ${
                                      isSelected
                                        ? 'text-navy-200'
                                        : 'text-navy-500'
                                    }`}>
                                      {model.version && `Version: ${model.version}`}
                                      {model.resilience_auc !== null && (
                                        <span className="ml-2">AUC: {model.resilience_auc.toFixed(3)}</span>
                                      )}
                                    </div>
                                  </div>
                                  {isSelected && (
                                    <CheckCircle2 className="h-5 w-5 text-white flex-shrink-0 ml-2" />
                                  )}
                                </div>
                              </button>
                            );
                          })}
                        </div>
                      </>
                    );
                  })()}
                  
                  {/* Add Bedrock Model Button */}
                  <button
                    type="button"
                    onClick={() => {
                      setShowBedrockModal(true);
                      setModelSearchQuery('');
                      setSelectedModelProvider(null);
                    }}
                    className="w-full flex items-center justify-center gap-2 px-4 py-3 border-2 border-dashed border-navy-300 rounded-lg text-navy-700 hover:border-navy-500 hover:bg-navy-50 transition-colors"
                  >
                    <Plus className="h-4 w-4" />
                    <span className="font-medium">Add Bedrock Model</span>
                  </button>
                </div>
                
                    {/* Hidden input for form validation */}
                    <input
                      type="hidden"
                      value={selectedModelId}
                      required
                    />
                  </div>
                  </div>

                  {/* Right Column: Scenario/Intensity Settings */}
                  <div className="space-y-6">
                    {/* Single Mode Options */}
                    {mode === 'single' && (
                      <>
                        <div>
                          <label className="block text-sm font-medium text-navy-700 mb-2">
                            Scenario
                          </label>
                          <select
                            value={selectedScenarioId}
                            onChange={(e) => setSelectedScenarioId(e.target.value)}
                            required
                            className="w-full border border-navy-300 rounded-lg px-4 py-2 focus:ring-2 focus:ring-navy-500 focus:border-navy-500"
                          >
                            {(scenarios || []).map((scenario) => (
                              <option key={scenario.id} value={scenario.id}>
                                {scenario.id} - {scenario.name}
                              </option>
                            ))}
                          </select>
                        </div>

                        <div>
                          <label className="block text-sm font-medium text-navy-700 mb-2">
                            Fault Intensity: {(intensity * 100).toFixed(0)}%
                          </label>
                          <input
                            type="range"
                            min="0"
                            max="1.0"
                            step="0.1"
                            value={intensity}
                            onChange={(e) => setIntensity(parseFloat(e.target.value))}
                            className="w-full"
                          />
                          <div className="flex justify-between text-xs text-navy-500 mt-1">
                            <span>0% (baseline)</span>
                            <span>100% (extreme)</span>
                          </div>
                        </div>
                      </>
                    )}

                    {/* Batch Mode Options */}
                    {mode === 'batch' && (
                      <>
                        <div>
                          <label className="block text-sm font-medium text-navy-700 mb-3">
                            Intensities to Test
                          </label>
                          <div className="flex flex-wrap gap-2">
                            {[0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0].map((value) => (
                              <button
                                key={value}
                                type="button"
                                onClick={() => toggleIntensity(value)}
                                className={`px-3 py-2 rounded-lg border text-sm font-medium transition-colors ${
                                  selectedIntensities.includes(value)
                                    ? 'bg-navy-800 text-white border-navy-800'
                                    : 'bg-white text-navy-700 border-navy-300 hover:border-navy-500'
                                }`}
                              >
                                {(value * 100).toFixed(0)}%
                              </button>
                            ))}
                          </div>
                        </div>

                        <div>
                          <label className="block text-sm font-medium text-navy-700 mb-2">
                            Trials per Intensity
                          </label>
                          <select
                            value={trialsPerIntensity}
                            onChange={(e) => setTrialsPerIntensity(parseInt(e.target.value))}
                            className="w-full border border-navy-300 rounded-lg px-4 py-2 focus:ring-2 focus:ring-navy-500 focus:border-navy-500"
                          >
                            {[1, 2, 3, 5, 8].map((n) => (
                              <option key={n} value={n}>
                                {n} trial{n > 1 ? 's' : ''}
                              </option>
                            ))}
                          </select>
                          <p className="text-sm text-navy-500 mt-2">
                            Total runs: {scenarios.length} scenarios × {selectedIntensities.length} intensities × {trialsPerIntensity} trials ={' '}
                            <strong>{scenarios.length * selectedIntensities.length * trialsPerIntensity}</strong> runs
                          </p>
                        </div>
                      </>
                    )}
                  </div>
                </div>
              </div>

              {/* Result Message and Actions - Fixed at bottom */}
              <div className="mt-6 pt-6 border-t border-navy-200 space-y-4">
                {submitResult && (
                  <div
                    className={`p-4 rounded-lg border ${
                      submitResult.success
                        ? 'bg-emerald-50 border-emerald-200'
                        : 'bg-rose-50 border-rose-200'
                    }`}
                  >
                    <div className="flex items-center">
                      {submitResult.success ? (
                        <CheckCircle2 className="h-5 w-5 text-emerald-600 mr-2" />
                      ) : (
                        <AlertCircle className="h-5 w-5 text-rose-600 mr-2" />
                      )}
                      <span
                        className={submitResult.success ? 'text-emerald-800' : 'text-rose-800'}
                      >
                        {submitResult.message}
                      </span>
                    </div>
                  </div>
                )}

                {/* Actions */}
                <div className="flex gap-3">
                  <button
                    type="button"
                    onClick={() => {
                      setShowRunModal(false);
                      setSubmitResult(null);
                      setModelSearchQuery('');
                      setSelectedModelProvider(null);
                    }}
                    className="flex-1 px-4 py-2 border border-navy-300 rounded-lg text-sm font-medium text-navy-700 hover:bg-navy-50"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="flex-1 px-4 py-2 bg-navy-800 text-white rounded-lg text-sm font-medium hover:bg-navy-700 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {submitting ? (
                      <span className="flex items-center justify-center">
                        <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                        Starting...
                      </span>
                    ) : (
                      <>
                        <Play className="h-4 w-4 inline mr-2" />
                        Start Benchmark
                      </>
                    )}
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Bedrock Model Selector Modal */}
      {showBedrockModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-[60] p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-7xl w-full max-h-[90vh] flex flex-col">
            {/* Fixed Header */}
            <div className="flex items-center justify-between p-6 border-b border-navy-200 flex-shrink-0">
              <h2 className="text-xl font-serif font-semibold text-navy-800">
                Select Bedrock Model
              </h2>
              <button
                onClick={() => {
                  setShowBedrockModal(false);
                  setSearchQuery('');
                  setSelectedProvider(null);
                }}
                className="text-navy-400 hover:text-navy-600"
              >
                <XIcon className="h-5 w-5" />
              </button>
            </div>

            {/* Fixed Search and Filter Section */}
            <div className="p-6 border-b border-navy-200 flex-shrink-0 space-y-4">
              {/* Search Bar */}
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-navy-400" />
                <input
                  type="text"
                  placeholder="Search by model name, ID, or provider..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-10 pr-4 py-2 border border-navy-300 rounded-lg focus:ring-2 focus:ring-navy-500 focus:border-navy-500 text-sm"
                />
              </div>

              {/* Provider Filter Pills */}
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => setSelectedProvider(null)}
                  className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
                    selectedProvider === null
                      ? 'bg-navy-800 text-white'
                      : 'bg-navy-100 text-navy-700 hover:bg-navy-200'
                  }`}
                >
                  All ({availableBedrockModels.length})
                </button>
                {providers.map((provider) => {
                  const providerCount = (availableBedrockModels || []).filter(
                    m => m.providerName === provider
                  ).length;
                  return (
                    <button
                      key={provider}
                      onClick={() => setSelectedProvider(provider)}
                      className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
                        selectedProvider === provider
                          ? 'bg-navy-800 text-white'
                          : 'bg-navy-100 text-navy-700 hover:bg-navy-200'
                      }`}
                    >
                      {provider} ({providerCount})
                    </button>
                  );
                })}
              </div>

              {/* Results Count */}
              {!bedrockLoading && !bedrockError && (
                <div className="text-sm text-navy-600">
                  {filteredBedrockModels.length === 0 ? (
                    <span className="text-navy-500">No models found</span>
                  ) : (
                    <span>
                      Showing {filteredBedrockModels.length} of {availableBedrockModels.length} models
                    </span>
                  )}
                </div>
              )}
            </div>

            {/* Scrollable Results Area */}
            <div className="flex-1 overflow-y-auto p-6 min-h-0">
              {bedrockLoading ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="h-8 w-8 animate-spin text-navy-400" />
                  <span className="ml-3 text-navy-600">Loading Bedrock models...</span>
                </div>
              ) : bedrockError ? (
                <div className="bg-rose-50 border border-rose-200 rounded-lg p-4">
                  <p className="text-rose-800">{bedrockError}</p>
                </div>
              ) : availableBedrockModels.length === 0 ? (
                <div className="text-center py-12">
                  <p className="text-navy-600">
                    All available Bedrock models have already been added to the database.
                  </p>
                </div>
              ) : filteredBedrockModels.length === 0 ? (
                <div className="text-center py-12">
                  <p className="text-navy-600 mb-2">No models match your search criteria.</p>
                  <p className="text-sm text-navy-500">
                    Try adjusting your search query or provider filter.
                  </p>
                </div>
              ) : (
                <div className="space-y-3">
                  {filteredBedrockModels.map((model) => {
                    const modelInDb = (models || []).find(m => m.name.toLowerCase() === model.modelId.toLowerCase());
                    const isSelected = modelInDb && selectedModelId === modelInDb.id;
                    const isRecentlyAdded = modelInDb && recentlyAddedModelId === modelInDb.id;
                    
                    return (
                      <div
                        key={model.modelId}
                        className={`flex items-center justify-between p-3 rounded-lg border transition-all ${
                          isSelected || isRecentlyAdded
                            ? 'bg-emerald-50 border-emerald-400 border-2'
                            : 'bg-white border-navy-200 hover:border-navy-300 hover:bg-navy-50'
                        }`}
                      >
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 mb-1">
                            <div className="font-medium text-navy-800 truncate">
                              {model.modelName}
                            </div>
                            <span className="inline-flex items-center px-2 py-0.5 bg-navy-100 text-navy-700 text-xs rounded-full font-medium flex-shrink-0">
                              {model.providerName}
                            </span>
                            {isSelected && (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 bg-emerald-600 text-white text-xs rounded-full flex-shrink-0">
                                <CheckCircle2 className="h-3 w-3" />
                                Selected
                              </span>
                            )}
                            {isRecentlyAdded && !isSelected && (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 bg-navy-600 text-white text-xs rounded-full flex-shrink-0">
                                Added
                              </span>
                            )}
                          </div>
                          <div className="text-xs text-navy-500 font-mono truncate">
                            {model.modelId}
                          </div>
                        </div>
                        <div className="ml-4 flex-shrink-0">
                          {modelInDb ? (
                            <button
                              type="button"
                              onClick={() => {
                                setSelectedModelId(modelInDb.id);
                                setRecentlyAddedModelId(null);
                              }}
                              className={`px-3 py-1.5 rounded text-sm font-medium transition-colors ${
                                isSelected
                                  ? 'bg-emerald-600 text-white hover:bg-emerald-700'
                                  : 'bg-navy-200 text-navy-700 hover:bg-navy-300'
                              }`}
                            >
                              {isSelected ? (
                                <span className="flex items-center gap-1">
                                  <CheckCircle2 className="h-3.5 w-3.5" />
                                  Selected
                                </span>
                              ) : (
                                'Select'
                              )}
                            </button>
                          ) : (
                            <button
                              onClick={() => handleCreateModel(model, true)}
                              disabled={creatingModel}
                              className="px-3 py-1.5 bg-navy-800 text-white rounded hover:bg-navy-700 disabled:opacity-50 disabled:cursor-not-allowed text-sm font-medium flex items-center gap-1"
                            >
                              {creatingModel ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              ) : (
                                <>
                                  <Plus className="h-3.5 w-3.5" />
                                  Add
                                </>
                              )}
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
