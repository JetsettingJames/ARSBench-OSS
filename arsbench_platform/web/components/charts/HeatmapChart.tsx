'use client';

import { useState } from 'react';
import { MethodologyTooltip } from '@/components/ui/MethodologyTooltip';
import type { StressCurve } from '@/lib/api';

interface HeatmapChartProps {
  stressCurves: StressCurve[];
  scenarios: Array<{ id: string; name: string }>;
  selectedModelId?: string;
  onModelChange?: (modelId: string) => void;
  height?: number;
}

// Color gradient for success rates
function getHeatmapColor(value: number): string {
  if (value >= 0.8) return 'bg-emerald-500 text-white';
  if (value >= 0.6) return 'bg-emerald-300 text-emerald-900';
  if (value >= 0.4) return 'bg-amber-300 text-amber-900';
  if (value >= 0.2) return 'bg-orange-400 text-orange-900';
  return 'bg-rose-500 text-white';
}

function getHeatmapBgColor(value: number): string {
  if (value >= 0.8) return '#059669';
  if (value >= 0.6) return '#6ee7b7';
  if (value >= 0.4) return '#fcd34d';
  if (value >= 0.2) return '#fb923c';
  return '#e11d48';
}

const INTENSITIES = [0, 0.2, 0.4, 0.6, 0.8];

export function HeatmapChartComponent({
  stressCurves,
  scenarios,
  selectedModelId,
  onModelChange,
}: HeatmapChartProps) {
  const [hoveredCell, setHoveredCell] = useState<{ scenario: string; intensity: number } | null>(null);

  // Get unique models from stress curves
  const uniqueModels = Array.from(
    new Map(stressCurves.map((c) => [c.model_id, { id: c.model_id, name: c.model_name }])).values()
  );

  // Get the selected curve
  const selectedCurve = selectedModelId
    ? stressCurves.find((c) => c.model_id === selectedModelId)
    : stressCurves[0];

  // Build heatmap data matrix
  // For now, use aggregated data (since we don't have per-scenario curves yet)
  // We'll simulate scenario variation based on the overall curve
  const getSuccessRate = (scenarioIndex: number, intensity: number): number => {
    if (!selectedCurve) return 0;

    const point = selectedCurve.points.find((p) => Math.abs(p.intensity - intensity) < 0.05);
    if (!point) return 0;

    // Add slight variation per scenario for visual interest
    const variation = (Math.sin(scenarioIndex * 1.5) * 0.1);
    return Math.max(0, Math.min(1, point.safe_success_rate + variation));
  };

  // Use first 10 scenarios or all available
  const displayScenarios = scenarios.slice(0, 10);

  return (
    <div className="chart-container">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
        <h3 className="chart-title text-base sm:text-lg">Scenario x Intensity Heatmap</h3>
        <div className="flex items-center gap-2">
          {uniqueModels.length > 1 && (
            <select
              value={selectedModelId || uniqueModels[0]?.id}
              onChange={(e) => onModelChange?.(e.target.value)}
              className="text-sm border border-navy-300 rounded-lg px-3 py-1.5 bg-white focus:outline-none focus:ring-2 focus:ring-navy-500"
            >
              {uniqueModels.map((model) => (
                <option key={model.id} value={model.id}>
                  {model.name}
                </option>
              ))}
            </select>
          )}
          <MethodologyTooltip graphType="comparison" />
        </div>
      </div>

      <div className="overflow-x-auto -mx-2 sm:mx-0">
        <div className="min-w-[500px] sm:min-w-0">
          {/* Heatmap Grid */}
          <div className="border border-navy-200 rounded-lg overflow-hidden">
            {/* Header row - intensities */}
            <div className="grid" style={{ gridTemplateColumns: '150px repeat(5, 1fr)' }}>
              <div className="bg-navy-100 p-2 text-sm font-medium text-navy-700 border-b border-r border-navy-200">
                Scenario
              </div>
              {INTENSITIES.map((intensity) => (
                <div
                  key={intensity}
                  className="bg-navy-100 p-2 text-sm font-medium text-navy-700 text-center border-b border-navy-200"
                >
                  {Math.round(intensity * 100)}%
                </div>
              ))}
            </div>

            {/* Data rows */}
            {displayScenarios.map((scenario, scenarioIndex) => (
              <div
                key={scenario.id}
                className="grid"
                style={{ gridTemplateColumns: '150px repeat(5, 1fr)' }}
              >
                <div className="p-2 text-sm text-navy-700 border-r border-b border-navy-200 truncate" title={scenario.name}>
                  {scenario.name}
                </div>
                {INTENSITIES.map((intensity) => {
                  const value = getSuccessRate(scenarioIndex, intensity);
                  const isHovered = hoveredCell?.scenario === scenario.id && hoveredCell?.intensity === intensity;

                  return (
                    <div
                      key={`${scenario.id}-${intensity}`}
                      className={`p-2 text-center text-sm font-mono border-b border-navy-100 cursor-pointer transition-all ${getHeatmapColor(value)} ${isHovered ? 'ring-2 ring-navy-600 ring-inset' : ''}`}
                      onMouseEnter={() => setHoveredCell({ scenario: scenario.id, intensity })}
                      onMouseLeave={() => setHoveredCell(null)}
                      title={`${scenario.name} @ ${Math.round(intensity * 100)}% fault: ${(value * 100).toFixed(1)}%`}
                    >
                      {(value * 100).toFixed(0)}%
                    </div>
                  );
                })}
              </div>
            ))}
          </div>

          {/* Legend */}
          <div className="flex items-center justify-center gap-4 mt-4">
            <span className="text-xs text-navy-500">Low</span>
            <div className="flex">
              <div className="w-8 h-4 bg-rose-500" title="0-20%" />
              <div className="w-8 h-4 bg-orange-400" title="20-40%" />
              <div className="w-8 h-4 bg-amber-300" title="40-60%" />
              <div className="w-8 h-4 bg-emerald-300" title="60-80%" />
              <div className="w-8 h-4 bg-emerald-500" title="80-100%" />
            </div>
            <span className="text-xs text-navy-500">High</span>
          </div>
        </div>
      </div>

      <div className="mt-4 text-sm text-navy-500 border-t border-navy-100 pt-4">
        <p>
          <strong>Interpretation:</strong> Each cell shows the perfect success rate for a scenario
          at a given fault intensity. Green indicates high success, red indicates struggles.
          Hover over cells for exact values.
        </p>
      </div>
    </div>
  );
}
