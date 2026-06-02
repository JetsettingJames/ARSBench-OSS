'use client';

import {
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ZAxis,
  Legend,
  Line,
  ComposedChart,
} from 'recharts';
import { MethodologyTooltip } from '@/components/ui/MethodologyTooltip';
import type { Model, StressCurve } from '@/lib/api';

// Provider color mapping
const PROVIDER_COLORS: Record<string, string> = {
  openai: '#0284c7',
  anthropic: '#ea580c',
  google: '#059669',
  meta: '#7c3aed',
  amazon: '#dc2626',
  mistral: '#0891b2',
  default: '#486581',
};

/**
 * Get release date from model metadata or parse from model name.
 * Returns timestamp in milliseconds or null if not found.
 */
function getModelReleaseDate(model: Model): number | null {
  // First, check metadata for fetched release date
  const metadataDate = model.metadata?.release_date;
  if (metadataDate) {
    return new Date(metadataDate).getTime();
  }

  // Fallback: parse date from model name (e.g., -20241022)
  const dateMatch = model.name.match(/-(\d{4})(\d{2})(\d{2})/);
  if (dateMatch) {
    const [, year, month, day] = dateMatch;
    return new Date(`${year}-${month}-${day}`).getTime();
  }

  return null;
}

function getProviderColor(provider: string): string {
  return PROVIDER_COLORS[provider.toLowerCase()] || PROVIDER_COLORS.default;
}

interface ScatterChartProps {
  models: Model[];
  stressCurves: StressCurve[];
  mode: 'speed-accuracy' | 'timeline';
  height?: number;
}

interface DataPoint {
  name: string;
  provider: string;
  x: number;
  y: number;
  auc: number;
  color: string;
  releaseDate?: number | null;
}

export function ScatterChartComponent({
  models,
  stressCurves,
  mode,
  height = 400,
}: ScatterChartProps) {
  // Group models by provider for evolution lines
  const providerGroups: Record<string, DataPoint[]> = {};

  const dataPoints: DataPoint[] = models
    .filter((m) => m.safe_success_rate !== null)
    .map((model) => {
      const curve = stressCurves.find((c) => c.model_id === model.id);
      const releaseDate = getModelReleaseDate(model);

      // Calculate average tool calls from curve data if available
      const avgToolCalls = curve?.points.reduce((sum, p) => sum + p.trials, 0) || 10;

      const point: DataPoint = {
        name: model.name,
        provider: model.provider,
        x: mode === 'speed-accuracy' ? avgToolCalls : (releaseDate || 0),
        y: (model.safe_success_rate || 0) * 100,
        auc: curve?.resilience_auc || model.resilience_auc || 0,
        color: getProviderColor(model.provider),
        releaseDate,
      };

      // Group by provider for evolution lines
      if (!providerGroups[model.provider]) {
        providerGroups[model.provider] = [];
      }
      providerGroups[model.provider].push(point);

      return point;
    })
    // Filter out models without release dates for timeline mode
    .filter((p) => mode === 'speed-accuracy' || p.releaseDate !== null);

  // Sort provider groups by release date for evolution lines
  Object.values(providerGroups).forEach((group) => {
    group.sort((a, b) => (a.releaseDate || 0) - (b.releaseDate || 0));
  });

  // Calculate Y-axis domain based on actual data
  const yValues = dataPoints.map((d) => d.y);
  const minY = Math.min(...yValues);
  const maxY = Math.max(...yValues);
  // Add padding and round to nice numbers
  const yPadding = (maxY - minY) * 0.1 || 5;
  const yDomain: [number, number] = [
    Math.max(0, Math.floor((minY - yPadding) / 5) * 5),
    Math.min(100, Math.ceil((maxY + yPadding) / 5) * 5),
  ];

  const title = mode === 'speed-accuracy'
    ? 'Speed vs Accuracy Tradeoff'
    : 'Model Timeline';

  const xLabel = mode === 'speed-accuracy'
    ? 'Average Trials'
    : 'Release Date';

  const formatDate = (timestamp: number) => {
    const date = new Date(timestamp);
    return date.toLocaleDateString('en-US', { year: 'numeric', month: 'short' });
  };

  const CustomTooltip = ({ active, payload }: any) => {
    if (!active || !payload?.length) return null;
    const data = payload[0].payload as DataPoint;

    return (
      <div className="bg-white border border-navy-200 rounded-lg p-3 shadow-lg">
        <p className="font-semibold text-navy-800">{data.name}</p>
        <p className="text-sm text-navy-600 capitalize">{data.provider}</p>
        <div className="mt-2 space-y-1 text-sm">
          <p>Success Rate: <span className="font-mono">{data.y.toFixed(1)}%</span></p>
          <p>ARS: <span className="font-mono">{data.auc.toFixed(3)}</span></p>
          {mode === 'timeline' && data.releaseDate && (
            <p>Released: <span className="font-mono">{formatDate(data.releaseDate)}</span></p>
          )}
        </div>
      </div>
    );
  };

  // Create legend items from unique providers
  const uniqueProviders = [...new Set(dataPoints.map((d) => d.provider))];
  const legendPayload = uniqueProviders.map((provider) => ({
    value: provider.charAt(0).toUpperCase() + provider.slice(1),
    type: 'circle' as const,
    color: getProviderColor(provider),
  }));

  return (
    <div className="chart-container">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
        <h3 className="chart-title text-base sm:text-lg">{title}</h3>
        <MethodologyTooltip graphType="comparison" />
      </div>

      <div className="overflow-x-auto -mx-2 sm:mx-0">
        <div className="min-w-[600px] sm:min-w-0">
          <ResponsiveContainer width="100%" height={height}>
            <ComposedChart margin={{ top: 20, right: 30, bottom: 40, left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#d9e2ec" />
              <XAxis
                type="number"
                dataKey="x"
                name={xLabel}
                domain={['auto', 'auto']}
                scale="linear"
                tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98', fontSize: 12 }}
                tickFormatter={mode === 'timeline' ? (v) => formatDate(v) : undefined}
                label={{
                  value: xLabel,
                  position: 'insideBottom',
                  offset: -10,
                  style: { fontFamily: 'IBM Plex Sans', fill: '#486581' },
                }}
              />
              <YAxis
                type="number"
                dataKey="y"
                name="Success Rate"
                domain={yDomain}
                tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98', fontSize: 12 }}
                tickFormatter={(v) => `${v}%`}
                label={{
                  value: 'ARS (%)',
                  angle: -90,
                  position: 'insideLeft',
                  style: { fontFamily: 'IBM Plex Sans', fill: '#486581' },
                }}
              />
              <ZAxis
                type="number"
                dataKey="auc"
                range={[60, 400]}
                name="ARS"
              />
              <Tooltip content={<CustomTooltip />} />
              <Legend payload={legendPayload} wrapperStyle={{ paddingTop: 10 }} />

              {/* Render evolution lines connecting models from same provider (timeline mode only) */}
              {mode === 'timeline' &&
                uniqueProviders.map((provider) => {
                  const providerData = providerGroups[provider];
                  if (!providerData || providerData.length < 2) return null;
                  return (
                    <Line
                      key={`line-${provider}`}
                      data={providerData}
                      type="monotone"
                      dataKey="y"
                      stroke={getProviderColor(provider)}
                      strokeWidth={2}
                      strokeOpacity={0.6}
                      dot={false}
                      connectNulls
                      legendType="none"
                    />
                  );
                })}

              {/* Render scatter points grouped by provider */}
              {uniqueProviders.map((provider) => (
                <Scatter
                  key={provider}
                  name={provider}
                  data={dataPoints.filter((d) => d.provider === provider)}
                  fill={getProviderColor(provider)}
                  fillOpacity={0.8}
                />
              ))}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="mt-4 text-sm text-navy-500 border-t border-navy-100 pt-4">
        {mode === 'speed-accuracy' ? (
          <p>
            <strong>Interpretation:</strong> Points toward the top-left indicate better efficiency
            (high success with fewer trials). Point size reflects ARS.
          </p>
        ) : (
          <p>
            <strong>Interpretation:</strong> Shows how model performance evolved over time.
            Newer models (right) often show improved resilience. Point size reflects ARS.
          </p>
        )}
      </div>
    </div>
  );
}
