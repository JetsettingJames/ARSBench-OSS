'use client';

import { useEffect, useState, useRef } from 'react';
import { TrendingDown, Timer, Calendar, Radar, Grid3X3, RefreshCw } from 'lucide-react';
import {
  getModels,
  getStressCurves,
  getBehavioralMetrics,
  getScenarios,
  fetchAllReleaseDates,
  filterModelsWithFullCoverage,
  getModelIdsPotentiallyQualified,
  formatModelName,
  type Model,
  type StressCurve,
  type BehavioralMetrics,
  type Scenario,
} from '@/lib/api';
import { AreaStressCurveChart } from '@/components/charts/AreaStressCurve';
import { ScatterChartComponent } from '@/components/charts/ScatterChart';
import { RadarChartComponent } from '@/components/charts/RadarChart';
import { HeatmapChartComponent } from '@/components/charts/HeatmapChart';
import { ChartControls, prepareCSVData } from '@/components/charts/ChartControls';

const CHART_TYPES = [
  { id: 'stress', label: 'Stress Curve', icon: TrendingDown },
  { id: 'scatter-speed', label: 'Speed vs Accuracy', icon: Timer },
  { id: 'scatter-timeline', label: 'Model Timeline', icon: Calendar },
  { id: 'radar', label: 'Model Profile', icon: Radar },
  { id: 'heatmap', label: 'Scenario Heatmap', icon: Grid3X3 },
] as const;

type ChartType = typeof CHART_TYPES[number]['id'];

const PROVIDER_COLORS: Record<string, string> = {
  openai: '#0284c7',
  anthropic: '#ea580c',
  google: '#059669',
  meta: '#7c3aed',
  amazon: '#dc2626',
  mistral: '#0891b2',
};

export default function ComparePage() {
  const [allModels, setAllModels] = useState<Model[]>([]);
  const [qualifiedModels, setQualifiedModels] = useState<Model[]>([]);
  const [showAllModels, setShowAllModels] = useState(false);
  const [selectedModelIds, setSelectedModelIds] = useState<string[]>([]);
  const [stressCurves, setStressCurves] = useState<StressCurve[]>([]);
  const [allStressCurves, setAllStressCurves] = useState<StressCurve[]>([]);
  const [behavioralMetrics, setBehavioralMetrics] = useState<BehavioralMetrics[]>([]);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeChart, setActiveChart] = useState<ChartType>('stress');
  const [selectedProviders, setSelectedProviders] = useState<Set<string>>(new Set());
  const [heatmapModelId, setHeatmapModelId] = useState<string>('');
  const [fetchingReleaseDates, setFetchingReleaseDates] = useState(false);
  const chartRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    async function loadData() {
      try {
        const [modelsData, scenariosData] = await Promise.all([
          getModels(),
          getScenarios(),
        ]);
        setAllModels(modelsData);
        setScenarios(scenariosData);

        const providers = new Set(modelsData.map((m) => m.provider));
        setSelectedProviders(providers);

        const potentialIds = getModelIdsPotentiallyQualified(modelsData);
        if (potentialIds.length > 0) {
          const curves = await getStressCurves({ model_ids: potentialIds });
          setAllStressCurves(curves);
          const qualified = filterModelsWithFullCoverage(modelsData, curves);
          setQualifiedModels(qualified);
          const defaultIds = qualified.slice(0, 3).map((m) => m.id);
          setSelectedModelIds(defaultIds);
          if (qualified.length > 0) {
            setHeatmapModelId(qualified[0].id);
          }
        }
      } catch (error) {
        console.error('Failed to load:', error);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  const models = showAllModels ? allModels : qualifiedModels;
  const hiddenCount = allModels.length - qualifiedModels.length;

  useEffect(() => {
    if (selectedModelIds.length === 0) {
      setStressCurves([]);
      setBehavioralMetrics([]);
      return;
    }
    Promise.all([
      getStressCurves({ model_ids: selectedModelIds }),
      getBehavioralMetrics(),
    ]).then(([curves, metrics]) => {
      setStressCurves(curves);
      setBehavioralMetrics(metrics.filter((m) => selectedModelIds.includes(m.model_id)));
    }).catch(console.error);
  }, [selectedModelIds]);

  const toggleModel = (modelId: string) => {
    setSelectedModelIds((prev) =>
      prev.includes(modelId) ? prev.filter((id) => id !== modelId) : [...prev, modelId]
    );
  };

  const toggleProvider = (provider: string) => {
    setSelectedProviders((prev) => {
      const next = new Set(prev);
      if (next.has(provider)) {
        next.delete(provider);
      } else {
        next.add(provider);
      }
      return next;
    });
  };

  const filteredModels = models.filter((m) => selectedProviders.has(m.provider));
  const selectedModels = filteredModels.filter((m) => selectedModelIds.includes(m.id));
  const uniqueProviders = [...new Set(allModels.map((m) => m.provider))];

  const getCSVData = () => {
    return selectedModels.map((m) => ({
      model: m.name,
      provider: m.provider,
      safe_success_rate: m.safe_success_rate,
      resilience_auc: m.resilience_auc,
      total_runs: m.total_runs,
    }));
  };

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-12">
        <div className="animate-pulse space-y-4">
          <div className="h-8 bg-navy-200 rounded w-1/4"></div>
          <div className="h-64 bg-navy-200 rounded"></div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      <div className="mb-8">
        <h1 className="section-header">Compare Models</h1>
        <p className="text-navy-600">Select models to compare their resilience metrics.</p>
      </div>

      {/* Provider Filter */}
      <div className="bg-white rounded-lg border border-navy-200 p-4 mb-4">
        <h3 className="text-sm font-medium text-navy-700 mb-2">Filter by Provider</h3>
        <div className="flex flex-wrap gap-2">
          {uniqueProviders.map((provider) => (
            <label key={provider} className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={selectedProviders.has(provider)}
                onChange={() => toggleProvider(provider)}
                className="rounded border-navy-300 text-navy-600 focus:ring-navy-500"
              />
              <span className="flex items-center gap-1.5 text-sm text-navy-700 capitalize">
                <span
                  className="w-2.5 h-2.5 rounded-full"
                  style={{ backgroundColor: PROVIDER_COLORS[provider] || '#486581' }}
                />
                {provider}
              </span>
            </label>
          ))}
        </div>
      </div>

      {/* Model Selection */}
      <div className="bg-white rounded-lg border border-navy-200 p-6 mb-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="font-serif font-semibold text-navy-800">Select Models</h2>
            <p className="text-navy-500 text-sm mt-1">Models with full coverage shown by default.</p>
          </div>
          {hiddenCount > 0 && (
            <button
              onClick={() => setShowAllModels(!showAllModels)}
              className={`px-3 py-1.5 text-sm font-medium rounded-lg transition-colors ${
                showAllModels ? 'bg-navy-800 text-white' : 'bg-navy-100 text-navy-700 hover:bg-navy-200'
              }`}
            >
              {showAllModels ? `Hide ${hiddenCount} Incomplete` : `Show All (+${hiddenCount})`}
            </button>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          {filteredModels.map((model) => (
            <button
              key={model.id}
              onClick={() => toggleModel(model.id)}
              className={`px-3 py-1.5 rounded-lg border text-sm font-medium transition-colors ${
                selectedModelIds.includes(model.id)
                  ? 'bg-navy-800 text-white border-navy-800'
                  : 'bg-white text-navy-700 border-navy-300 hover:border-navy-500'
              }`}
            >
              {formatModelName(model.name)}
            </button>
          ))}
        </div>
      </div>

      {/* Chart Type Selector */}
      <div className="flex overflow-x-auto gap-2 pb-2 mb-6 -mx-4 px-4 sm:mx-0 sm:px-0">
        {CHART_TYPES.map((type) => {
          const Icon = type.icon;
          return (
            <button
              key={type.id}
              onClick={() => setActiveChart(type.id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium whitespace-nowrap transition-colors flex-shrink-0 ${
                activeChart === type.id
                  ? 'bg-navy-800 text-white'
                  : 'bg-white text-navy-700 border border-navy-300 hover:border-navy-500'
              }`}
            >
              <Icon className="h-4 w-4" />
              {type.label}
            </button>
          );
        })}
      </div>

      {/* Chart Display */}
      {selectedModelIds.length > 0 && selectedModels.length > 0 && (
        <div className="bg-white rounded-lg border border-navy-200 p-6" ref={chartRef}>
          <div className="flex justify-end items-center gap-2 mb-2">
            {activeChart === 'scatter-timeline' && (
              <button
                onClick={async () => {
                  setFetchingReleaseDates(true);
                  try {
                    await fetchAllReleaseDates();
                    // Refresh models data to get updated release dates
                    const modelsData = await getModels();
                    setAllModels(modelsData);
                    const potentialIds = getModelIdsPotentiallyQualified(modelsData);
                    if (potentialIds.length > 0) {
                      const curves = await getStressCurves({ model_ids: potentialIds });
                      setAllStressCurves(curves);
                      const qualified = filterModelsWithFullCoverage(modelsData, curves);
                      setQualifiedModels(qualified);
                    }
                  } catch (error) {
                    console.error('Failed to fetch release dates:', error);
                  } finally {
                    setFetchingReleaseDates(false);
                  }
                }}
                disabled={fetchingReleaseDates}
                className="flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-navy-700 bg-navy-100 hover:bg-navy-200 rounded-lg transition-colors disabled:opacity-50"
              >
                <RefreshCw className={`h-4 w-4 ${fetchingReleaseDates ? 'animate-spin' : ''}`} />
                {fetchingReleaseDates ? 'Fetching...' : 'Fetch Release Dates'}
              </button>
            )}
            <ChartControls
              chartRef={chartRef}
              chartTitle={CHART_TYPES.find((t) => t.id === activeChart)?.label || 'chart'}
              csvData={prepareCSVData(getCSVData())}
            />
          </div>

          {activeChart === 'stress' && stressCurves.length > 0 && (
            <AreaStressCurveChart data={stressCurves} showErrorBars showAreaFill />
          )}

          {activeChart === 'scatter-speed' && (
            <ScatterChartComponent
              models={selectedModels}
              stressCurves={stressCurves}
              mode="speed-accuracy"
            />
          )}

          {activeChart === 'scatter-timeline' && (
            <ScatterChartComponent
              models={filteredModels.filter((m) => m.safe_success_rate !== null)}
              stressCurves={allStressCurves}
              mode="timeline"
            />
          )}

          {activeChart === 'radar' && (
            <RadarChartComponent
              models={selectedModels}
              stressCurves={stressCurves}
              behavioralMetrics={behavioralMetrics}
            />
          )}

          {activeChart === 'heatmap' && (
            <HeatmapChartComponent
              stressCurves={stressCurves}
              scenarios={scenarios}
              selectedModelId={heatmapModelId}
              onModelChange={setHeatmapModelId}
            />
          )}
        </div>
      )}

      {selectedModelIds.length === 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 text-amber-700 text-sm">
          Select at least one model to see comparison charts.
        </div>
      )}

      {/* Interpretation Guide */}
      <div className="mt-8 bg-navy-100 rounded-lg p-4 sm:p-6 border border-navy-200">
        <h3 className="font-serif font-semibold text-navy-800 mb-3">About These Charts</h3>
        <div className="text-xs sm:text-sm text-navy-600 space-y-2">
          <p><strong>Stress Curve:</strong> Shows how success degrades as fault intensity increases. Error bars show statistical variance.</p>
          <p><strong>Speed vs Accuracy:</strong> Reveals efficiency tradeoffs. Top-left is optimal (high success, fewer trials).</p>
          <p><strong>Model Timeline:</strong> Shows how resilience evolved over time. Newer models often have improved resilience.</p>
          <p><strong>Model Profile:</strong> Radar chart comparing models across 5 dimensions simultaneously.</p>
          <p><strong>Scenario Heatmap:</strong> Matrix view showing per-scenario success at each fault intensity.</p>
        </div>
      </div>
    </div>
  );
}
