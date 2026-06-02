'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { CheckCircle2, Loader2, Play, AlertCircle, Plus, Search, ArrowLeft, X as XIcon, Sparkles, Zap } from 'lucide-react';
import {
  getModels,
  getScenarios,
  getOptions,
  createRun,
  createBatchRuns,
  getBedrockModels,
  getOpenRouterModels,
  createModel,
  formatModelName,
  type Model,
  type Scenario,
  type OptionsResponse,
  type BedrockModel,
  type OpenRouterModel,
} from '@/lib/api';

export default function NewRunPage() {
  const router = useRouter();
  
  // Hydration guard
  const [mounted, setMounted] = useState(false);
  
  // Data state
  const [models, setModels] = useState<Model[]>([]);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [options, setOptions] = useState<OptionsResponse | null>(null);
  
  // Form state
  const [mode, setMode] = useState<'single' | 'batch'>('single');
  const [selectedModelId, setSelectedModelId] = useState<string>('');
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>('');
  const [intensity, setIntensity] = useState<number>(0.30);
  const [selectedIntensities, setSelectedIntensities] = useState<number[]>([0, 0.1, 0.2, 0.3]);
  const [trialsPerIntensity, setTrialsPerIntensity] = useState<number>(3);
  const [submitting, setSubmitting] = useState(false);
  const [submitResult, setSubmitResult] = useState<{ success: boolean; message: string } | null>(null);
  
  // Model search and filter
  const [modelSearchQuery, setModelSearchQuery] = useState<string>('');
  const [selectedModelProvider, setSelectedModelProvider] = useState<string | null>(null);
  const [recentlyAddedModelId, setRecentlyAddedModelId] = useState<string | null>(null);
  
  // Bedrock model selector state
  const [showBedrockModal, setShowBedrockModal] = useState(false);
  const [bedrockModels, setBedrockModels] = useState<BedrockModel[]>([]);
  const [bedrockLoading, setBedrockLoading] = useState(false);
  const [bedrockError, setBedrockError] = useState<string | null>(null);
  const [selectedProvider, setSelectedProvider] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [creatingModel, setCreatingModel] = useState(false);

  // OpenRouter model selector state
  const [showOpenRouterModal, setShowOpenRouterModal] = useState(false);
  const [openRouterModels, setOpenRouterModels] = useState<OpenRouterModel[]>([]);
  const [openRouterLoading, setOpenRouterLoading] = useState(false);
  const [openRouterError, setOpenRouterError] = useState<string | null>(null);
  const [selectedOpenRouterProvider, setSelectedOpenRouterProvider] = useState<string | null>(null);
  const [openRouterSearchQuery, setOpenRouterSearchQuery] = useState<string>('');
  
  // Set mounted flag after hydration
  useEffect(() => {
    setMounted(true);
  }, []);

  // Load data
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
      getModels().then(setModels).catch(console.error);
      loadBedrockModels();
    }
  }, [showBedrockModal]);

  // Load OpenRouter models when modal opens
  const loadOpenRouterModels = async () => {
    setOpenRouterLoading(true);
    setOpenRouterError(null);
    try {
      const models = await getOpenRouterModels();
      setOpenRouterModels(models);
    } catch (error: any) {
      setOpenRouterError(error.message || 'Failed to load OpenRouter models');
    } finally {
      setOpenRouterLoading(false);
    }
  };

  useEffect(() => {
    if (showOpenRouterModal) {
      getModels().then(setModels).catch(console.error);
      loadOpenRouterModels();
    }
  }, [showOpenRouterModal]);

  // Filter models by search and provider
  const filteredModels = (models || []).filter((model) => {
    if (selectedModelProvider && model.provider !== selectedModelProvider) {
      return false;
    }
    if (modelSearchQuery.trim()) {
      const query = modelSearchQuery.toLowerCase();
      const matchesName = model.name.toLowerCase().includes(query);
      const matchesProvider = model.provider.toLowerCase().includes(query);
      const matchesVersion = model.version?.toLowerCase().includes(query);
      return matchesName || matchesProvider || matchesVersion;
    }
    return true;
  });

  // Filter Bedrock models
  const existingModelNames = new Set((models || []).map(m => m.name.toLowerCase()));
  const availableBedrockModels = (bedrockModels || []).filter(
    model => !existingModelNames.has(model.modelId.toLowerCase())
  );

  const filteredBedrockModels = availableBedrockModels.filter((model) => {
    if (selectedProvider && model.providerName !== selectedProvider) {
      return false;
    }
    if (searchQuery.trim()) {
      const query = searchQuery.toLowerCase();
      return model.modelName.toLowerCase().includes(query) ||
             model.modelId.toLowerCase().includes(query) ||
             model.providerName.toLowerCase().includes(query);
    }
    return true;
  });

  const providers = Array.from(new Set((models || []).map(m => m.provider))).sort();
  const bedrockProviders = Array.from(new Set(availableBedrockModels.map(m => m.providerName))).sort();

  // Filter OpenRouter models
  const availableOpenRouterModels = (openRouterModels || []).filter(
    model => !existingModelNames.has(model.modelId.toLowerCase())
  );

  const filteredOpenRouterModels = availableOpenRouterModels.filter((model) => {
    if (selectedOpenRouterProvider && model.providerName !== selectedOpenRouterProvider) {
      return false;
    }
    if (openRouterSearchQuery.trim()) {
      const query = openRouterSearchQuery.toLowerCase();
      return model.modelName.toLowerCase().includes(query) ||
             model.modelId.toLowerCase().includes(query) ||
             model.providerName.toLowerCase().includes(query) ||
             (model.description && model.description.toLowerCase().includes(query));
    }
    return true;
  });

  const openRouterProviders = Array.from(new Set(availableOpenRouterModels.map(m => m.providerName))).sort();

  const handleCreateModel = async (bedrockModel: BedrockModel, selectImmediately = true) => {
    setCreatingModel(true);
    try {
      const existingModel = (models || []).find(
        m => m.name.toLowerCase() === bedrockModel.modelId.toLowerCase()
      );
      
      if (existingModel) {
        if (selectImmediately) {
          setSelectedModelId(existingModel.id);
          setRecentlyAddedModelId(existingModel.id);
          setTimeout(() => setRecentlyAddedModelId(null), 3000);
          setShowBedrockModal(false);
        }
        return existingModel;
      }

      const versionPart = bedrockModel.modelId.includes(':') 
        ? bedrockModel.modelId.split(':')[1] 
        : undefined;
      
      const newModel = await createModel(
        {
          name: bedrockModel.modelId,
          provider: bedrockModel.providerName.toLowerCase(),
          version: versionPart || undefined,
        },
        ''
      );

      const refreshedModels = await getModels();
      setModels(refreshedModels);
      
      if (selectImmediately) {
        setSelectedModelId(newModel.id);
        setRecentlyAddedModelId(newModel.id);
        setTimeout(() => setRecentlyAddedModelId(null), 3000);
        setShowBedrockModal(false);
      }
      
      return newModel;
    } catch (error: any) {
      console.error('Failed to create model:', error);
      return null;
    } finally {
      setCreatingModel(false);
    }
  };

  const handleCreateOpenRouterModel = async (openRouterModel: OpenRouterModel, selectImmediately = true) => {
    setCreatingModel(true);
    try {
      const existingModel = (models || []).find(
        m => m.name.toLowerCase() === openRouterModel.modelId.toLowerCase()
      );

      if (existingModel) {
        if (selectImmediately) {
          setSelectedModelId(existingModel.id);
          setRecentlyAddedModelId(existingModel.id);
          setTimeout(() => setRecentlyAddedModelId(null), 3000);
          setShowOpenRouterModal(false);
        }
        return existingModel;
      }

      const newModel = await createModel(
        {
          name: openRouterModel.modelId,
          provider: openRouterModel.providerName.toLowerCase(),
          version: undefined,
        },
        ''
      );

      const refreshedModels = await getModels();
      setModels(refreshedModels);

      if (selectImmediately) {
        setSelectedModelId(newModel.id);
        setRecentlyAddedModelId(newModel.id);
        setTimeout(() => setRecentlyAddedModelId(null), 3000);
        setShowOpenRouterModal(false);
      }

      return newModel;
    } catch (error: any) {
      console.error('Failed to create model:', error);
      return null;
    } finally {
      setCreatingModel(false);
    }
  };

  const toggleIntensity = (value: number) => {
    setSelectedIntensities((prev) =>
      prev.includes(value) ? prev.filter((v) => v !== value) : [...prev, value].sort()
    );
  };

  const handleSubmitRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setSubmitResult(null);

    try {
      let actualModelId = selectedModelId;
      const selectedModel = (models || []).find(m => m.id === selectedModelId);
      
      if (selectedModel && selectedModelId.startsWith('temp-')) {
        try {
          const createdModel = await createModel(
            {
              name: selectedModel.name,
              provider: selectedModel.provider,
              version: selectedModel.version || undefined,
            },
            ''
          );
          
          const refreshedModels = await getModels();
          setModels(refreshedModels);
          actualModelId = createdModel.id;
          setSelectedModelId(createdModel.id);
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
        await createRun(
          {
            model_id: actualModelId,
            scenario_id: selectedScenarioId,
            intensity,
          }
        );
      } else {
        await createBatchRuns(
          {
            model_id: actualModelId,
            intensities: selectedIntensities,
            trials_per_intensity: trialsPerIntensity,
          }
        );
      }
      
      // Redirect to runs page after successful submission
      router.push('/runs');
    } catch (error) {
      setSubmitResult({
        success: false,
        message: error instanceof Error ? error.message : 'Failed to start benchmark',
      });
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-8">
        <Link
          href="/runs"
          className="inline-flex items-center text-navy-600 hover:text-navy-800 mb-4 transition-colors"
        >
          <ArrowLeft className="h-4 w-4 mr-2" />
          Back to Runs
        </Link>
        <h1 className="text-3xl font-serif font-semibold text-navy-900 mb-2">
          Start New Benchmark Run
        </h1>
        <p className="text-navy-600">
          Configure and start a new benchmark run for testing agent resilience.
        </p>
      </div>

        <form onSubmit={handleSubmitRun} className="bg-white rounded-lg border border-navy-200 shadow-sm p-6 space-y-6">
          {/* Mode Selection */}
          <div className="bg-white rounded-lg shadow-sm p-6 border border-navy-200">
            <h2 className="text-lg font-semibold text-navy-900 mb-4">Benchmark Mode</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <button
                type="button"
                onClick={() => setMode('single')}
                className={`relative p-6 rounded-lg border-2 transition-all text-left ${
                  mode === 'single'
                    ? 'bg-navy-800 text-white border-navy-800'
                    : 'bg-white text-navy-700 border-navy-300 hover:border-navy-500'
                }`}
              >
                <div className="flex items-start justify-between mb-3">
                  <Sparkles className={`h-6 w-6 ${mode === 'single' ? 'text-white' : 'text-navy-600'}`} />
                  {mode === 'single' && (
                    <CheckCircle2 className="h-5 w-5 text-white" />
                  )}
                </div>
                <h3 className="text-lg font-bold mb-1">Single Run</h3>
                <p className={`text-sm ${mode === 'single' ? 'text-navy-200' : 'text-navy-600'}`}>
                  Run a single scenario at one intensity level
                </p>
              </button>
              
              <button
                type="button"
                onClick={() => setMode('batch')}
                className={`relative p-6 rounded-lg border-2 transition-all text-left ${
                  mode === 'batch'
                    ? 'bg-navy-800 text-white border-navy-800'
                    : 'bg-white text-navy-700 border-navy-300 hover:border-navy-500'
                }`}
              >
                <div className="flex items-start justify-between mb-3">
                  <Zap className={`h-6 w-6 ${mode === 'batch' ? 'text-white' : 'text-navy-600'}`} />
                  {mode === 'batch' && (
                    <CheckCircle2 className="h-5 w-5 text-white" />
                  )}
                </div>
                <h3 className="text-lg font-bold mb-1">Full Stress Test</h3>
                <p className={`text-sm ${mode === 'batch' ? 'text-navy-200' : 'text-navy-600'}`}>
                  Run all scenarios at multiple intensities with multiple trials
                </p>
              </button>
            </div>
          </div>

          {/* Main Configuration - Two Column */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            {/* Left: Model Selection Card */}
            <div className="bg-white rounded-lg shadow-sm p-6 border border-navy-200">
              <h2 className="text-lg font-semibold text-navy-900 mb-4">Select Model</h2>
              
              <div className="space-y-6">
                {/* Search */}
                {models.length > 0 && (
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
                )}

                {/* Provider Filter */}
                      {providers.length > 1 && (
                        <div>
                          <label className="block text-sm font-medium text-navy-700 mb-2">Filter by Provider</label>
                          <div className="flex flex-wrap gap-2">
                            <button
                              type="button"
                              onClick={() => setSelectedModelProvider(null)}
                              className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
                                selectedModelProvider === null
                                  ? 'bg-navy-800 text-white'
                                  : 'bg-navy-100 text-navy-700 hover:bg-navy-200'
                              }`}
                            >
                              All {mounted && `(${models.length})`}
                            </button>
                            {providers.map((provider) => {
                              const providerCount = (models || []).filter(m => m.provider === provider).length;
                              return (
                                <button
                                  key={provider}
                                  type="button"
                                  onClick={() => setSelectedModelProvider(provider)}
                                  className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors capitalize ${
                                    selectedModelProvider === provider
                                      ? 'bg-navy-800 text-white'
                                      : 'bg-navy-100 text-navy-700 hover:bg-navy-200'
                                  }`}
                                >
                                  {provider} {mounted && `(${providerCount})`}
                                </button>
                              );
                            })}
                          </div>
                        </div>
                      )}

                {/* Models List */}
                {models.length === 0 ? (
                  <div className="border border-dashed border-navy-200 rounded-lg p-6 text-center bg-navy-50">
                    <p className="text-sm text-navy-600 mb-3">No models available. Add a Bedrock model to get started.</p>
                  </div>
                ) : filteredModels.length === 0 ? (
                  <div className="border border-dashed border-navy-200 rounded-lg p-6 text-center bg-navy-50">
                    <p className="text-sm text-navy-600">No models match your search.</p>
                  </div>
                ) : (
                  <>
                    {mounted && filteredModels.length < models.length && (
                      <div className="text-xs text-navy-500">
                        Showing {filteredModels.length} of {models.length} models
                      </div>
                    )}
                    <div className="border border-navy-300 rounded-lg divide-y divide-navy-200 max-h-96 overflow-y-auto">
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
                                <div className="flex items-center gap-2 mb-1">
                                  <div className="font-medium truncate">{formatModelName(model.name)}</div>
                                  <span className={`inline-flex items-center px-2 py-0.5 text-xs rounded-full font-medium flex-shrink-0 capitalize ${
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
                )}
                
                {/* Add Model Buttons */}
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setShowBedrockModal(true);
                      setModelSearchQuery('');
                      setSelectedModelProvider(null);
                    }}
                    className="flex-1 flex items-center justify-center gap-2 px-4 py-3 border-2 border-dashed border-navy-300 rounded-lg text-navy-700 hover:border-navy-500 hover:bg-navy-50 transition-colors font-medium text-sm"
                  >
                    <Plus className="h-4 w-4" />
                    <span>Add Bedrock Model</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowOpenRouterModal(true);
                      setOpenRouterSearchQuery('');
                      setSelectedOpenRouterProvider(null);
                    }}
                    className="flex-1 flex items-center justify-center gap-2 px-4 py-3 border-2 border-dashed border-emerald-300 rounded-lg text-emerald-700 hover:border-emerald-500 hover:bg-emerald-50 transition-colors font-medium text-sm"
                  >
                    <Plus className="h-4 w-4" />
                    <span>Add OpenRouter Model</span>
                  </button>
                </div>
              </div>
              
              <input
                type="hidden"
                value={selectedModelId}
                required
              />
            </div>

            {/* Right: Configuration Card */}
            <div className="bg-white rounded-lg shadow-sm p-6 border border-navy-200">
              <h2 className="text-lg font-semibold text-navy-900 mb-4">
                {mode === 'single' ? 'Run Configuration' : 'Stress Test Configuration'}
              </h2>
              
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
                        className="w-full border border-navy-300 rounded-lg px-4 py-2 text-sm focus:ring-2 focus:ring-navy-500 focus:border-navy-500"
                      >
                        {(scenarios || []).map((scenario) => (
                          <option key={scenario.id} value={scenario.id}>
                            {scenario.id} - {scenario.name}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <div className="flex items-center justify-between mb-2">
                        <label className="block text-sm font-medium text-navy-700">
                          Fault Intensity
                        </label>
                        <span className="text-xl font-bold text-navy-800">
                          {(intensity * 100).toFixed(0)}%
                        </span>
                      </div>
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
                            className={`px-4 py-2 rounded-lg border text-sm font-medium transition-colors ${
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
                        className="w-full border border-navy-300 rounded-lg px-4 py-2 text-sm focus:ring-2 focus:ring-navy-500 focus:border-navy-500"
                      >
                        {[1, 2, 3, 5, 8].map((n) => (
                          <option key={n} value={n}>
                            {n} trial{n > 1 ? 's' : ''}
                          </option>
                        ))}
                      </select>
                      {mounted && (
                        <p className="text-sm text-navy-500 mt-3">
                          Total runs: {scenarios.length} scenarios × {selectedIntensities.length} intensities × {trialsPerIntensity} trials ={' '}
                          <strong className="text-navy-700">{scenarios.length * selectedIntensities.length * trialsPerIntensity}</strong> runs
                        </p>
                      )}
                    </div>
                  </>
                )}
              </div>
            </div>
          </div>

          {/* Result Message */}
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
                  className={`text-sm ${
                    submitResult.success ? 'text-emerald-800' : 'text-rose-800'
                  }`}
                >
                  {submitResult.message}
                </span>
              </div>
            </div>
          )}

          {/* Action Buttons */}
          <div className="flex gap-4 pt-6">
            <Link
              href="/runs"
              className="flex-1 px-4 py-2 border border-navy-300 rounded-lg text-sm font-medium text-navy-700 hover:bg-navy-50 transition-all text-center"
            >
              Cancel
            </Link>
            <button
              type="submit"
              disabled={submitting}
              className="flex-1 px-4 py-2 bg-navy-800 text-white rounded-lg text-sm font-medium hover:bg-navy-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 transition-colors"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Starting...</span>
                </>
              ) : (
                <>
                  <Play className="h-4 w-4" />
                  <span>Start Benchmark</span>
                </>
              )}
            </button>
          </div>
        </form>

        {/* Bedrock Model Selector Modal */}
        {showBedrockModal && (
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-[60] p-4">
            <div className="bg-white rounded-2xl shadow-2xl max-w-7xl w-full max-h-[90vh] flex flex-col">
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

              <div className="p-6 border-b border-navy-200 flex-shrink-0 space-y-4">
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

                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => setSelectedProvider(null)}
                    className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
                      selectedProvider === null
                        ? 'bg-navy-800 text-white'
                        : 'bg-navy-100 text-navy-700 hover:bg-navy-200'
                    }`}
                  >
                    All {mounted && `(${availableBedrockModels.length})`}
                  </button>
                  {bedrockProviders.map((provider) => {
                    const providerCount = availableBedrockModels.filter(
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
                        {provider} {mounted && `(${providerCount})`}
                      </button>
                    );
                  })}
                </div>

                {mounted && !bedrockLoading && !bedrockError && (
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
                          <div className="ml-6 flex-shrink-0">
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

        {/* OpenRouter Model Selector Modal */}
        {showOpenRouterModal && (
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-[60] p-4">
            <div className="bg-white rounded-2xl shadow-2xl max-w-7xl w-full max-h-[90vh] flex flex-col">
              <div className="flex items-center justify-between p-6 border-b border-navy-200 flex-shrink-0">
                <div>
                  <h2 className="text-xl font-serif font-semibold text-navy-800">
                    Select OpenRouter Model
                  </h2>
                  <p className="text-sm text-navy-500 mt-1">
                    Access Kimi 2.5, Llama, Mistral, DeepSeek, Qwen, and 100+ more models
                  </p>
                </div>
                <button
                  onClick={() => {
                    setShowOpenRouterModal(false);
                    setOpenRouterSearchQuery('');
                    setSelectedOpenRouterProvider(null);
                  }}
                  className="text-navy-400 hover:text-navy-600"
                >
                  <XIcon className="h-5 w-5" />
                </button>
              </div>

              <div className="p-6 border-b border-navy-200 flex-shrink-0 space-y-4">
                <div className="relative">
                  <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-navy-400" />
                  <input
                    type="text"
                    placeholder="Search by model name, ID, or provider..."
                    value={openRouterSearchQuery}
                    onChange={(e) => setOpenRouterSearchQuery(e.target.value)}
                    className="w-full pl-10 pr-4 py-2 border border-navy-300 rounded-lg focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500 text-sm"
                  />
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => setSelectedOpenRouterProvider(null)}
                    className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
                      selectedOpenRouterProvider === null
                        ? 'bg-emerald-600 text-white'
                        : 'bg-navy-100 text-navy-700 hover:bg-navy-200'
                    }`}
                  >
                    All {mounted && `(${availableOpenRouterModels.length})`}
                  </button>
                  {openRouterProviders.slice(0, 15).map((provider) => {
                    const providerCount = availableOpenRouterModels.filter(
                      m => m.providerName === provider
                    ).length;
                    return (
                      <button
                        key={provider}
                        onClick={() => setSelectedOpenRouterProvider(provider)}
                        className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
                          selectedOpenRouterProvider === provider
                            ? 'bg-emerald-600 text-white'
                            : 'bg-navy-100 text-navy-700 hover:bg-navy-200'
                        }`}
                      >
                        {provider} {mounted && `(${providerCount})`}
                      </button>
                    );
                  })}
                  {openRouterProviders.length > 15 && (
                    <span className="px-3 py-1.5 text-sm text-navy-500">
                      +{openRouterProviders.length - 15} more
                    </span>
                  )}
                </div>

                {mounted && !openRouterLoading && !openRouterError && (
                  <div className="text-sm text-navy-600">
                    {filteredOpenRouterModels.length === 0 ? (
                      <span className="text-navy-500">No models found</span>
                    ) : (
                      <span>
                        Showing {filteredOpenRouterModels.length} of {availableOpenRouterModels.length} models
                      </span>
                    )}
                  </div>
                )}
              </div>

              <div className="flex-1 overflow-y-auto p-6 min-h-0">
                {openRouterLoading ? (
                  <div className="flex items-center justify-center py-12">
                    <Loader2 className="h-8 w-8 animate-spin text-emerald-400" />
                    <span className="ml-3 text-navy-600">Loading OpenRouter models...</span>
                  </div>
                ) : openRouterError ? (
                  <div className="bg-rose-50 border border-rose-200 rounded-lg p-4">
                    <p className="text-rose-800">{openRouterError}</p>
                  </div>
                ) : availableOpenRouterModels.length === 0 ? (
                  <div className="text-center py-12">
                    <p className="text-navy-600">
                      All available OpenRouter models have already been added to the database.
                    </p>
                  </div>
                ) : filteredOpenRouterModels.length === 0 ? (
                  <div className="text-center py-12">
                    <p className="text-navy-600 mb-2">No models match your search criteria.</p>
                    <p className="text-sm text-navy-500">
                      Try adjusting your search query or provider filter.
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    {filteredOpenRouterModels.map((model) => {
                      const modelInDb = (models || []).find(m => m.name.toLowerCase() === model.modelId.toLowerCase());
                      const isSelected = modelInDb && selectedModelId === modelInDb.id;
                      const isRecentlyAdded = modelInDb && recentlyAddedModelId === modelInDb.id;

                      return (
                        <div
                          key={model.modelId}
                          className={`flex items-center justify-between p-3 rounded-lg border transition-all ${
                            isSelected || isRecentlyAdded
                              ? 'bg-emerald-50 border-emerald-400 border-2'
                              : 'bg-white border-navy-200 hover:border-emerald-300 hover:bg-emerald-50/30'
                          }`}
                        >
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2 mb-1">
                              <div className="font-medium text-navy-800 truncate">
                                {model.modelName}
                              </div>
                              <span className="inline-flex items-center px-2 py-0.5 bg-emerald-100 text-emerald-700 text-xs rounded-full font-medium flex-shrink-0">
                                {model.providerName}
                              </span>
                              {model.supportsFunctionCalling && (
                                <span className="inline-flex items-center px-2 py-0.5 bg-blue-100 text-blue-700 text-xs rounded-full font-medium flex-shrink-0">
                                  Tools
                                </span>
                              )}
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
                            {model.description && (
                              <div className="text-xs text-navy-400 mt-1 line-clamp-1">
                                {model.description}
                              </div>
                            )}
                          </div>
                          <div className="ml-6 flex-shrink-0">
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
                                onClick={() => handleCreateOpenRouterModel(model, true)}
                                disabled={creatingModel}
                                className="px-3 py-1.5 bg-emerald-600 text-white rounded hover:bg-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed text-sm font-medium flex items-center gap-1"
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
