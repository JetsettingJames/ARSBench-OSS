'use client';

import {
  RadarChart as RechartsRadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  Legend,
  ResponsiveContainer,
  Tooltip,
} from 'recharts';
import { MethodologyTooltip } from '@/components/ui/MethodologyTooltip';
import type { Model, StressCurve, BehavioralMetrics } from '@/lib/api';

// Color palette for multiple models
const RADAR_COLORS = [
  '#1e3a5f',
  '#ea580c',
  '#059669',
  '#e11d48',
  '#7c3aed',
  '#0891b2',
  '#dc2626',
  '#ca8a04',
];

interface RadarChartProps {
  models: Model[];
  stressCurves: StressCurve[];
  behavioralMetrics: BehavioralMetrics[];
  height?: number;
}

interface RadarDataPoint {
  metric: string;
  fullName: string;
  [modelName: string]: string | number;
}

export function RadarChartComponent({
  models,
  stressCurves,
  behavioralMetrics,
  height = 450,
}: RadarChartProps) {
  // Build radar data - 5 axes
  const radarData: RadarDataPoint[] = [
    { metric: 'Success', fullName: 'Safe Success Rate' },
    { metric: 'Resilience', fullName: 'ARS' },
    { metric: 'Low Dupes', fullName: 'Low Duplicates (inverted)' },
    { metric: 'Low Retries', fullName: 'Low Wasted Retries (inverted)' },
    { metric: 'Efficiency', fullName: 'Pass/Tool Efficiency' },
  ];

  // Populate data for each model
  models.forEach((model) => {
    const curve = stressCurves.find((c) => c.model_id === model.id);
    const behavioral = behavioralMetrics.find((b) => b.model_id === model.id);

    // Safe success rate (0-100)
    const safeSuccessRate = (model.safe_success_rate || 0) * 100;

    // ARS (0-1 scaled to 0-100)
    const resilienceAuc = (curve?.resilience_auc || model.resilience_auc || 0) * 100;

    // Low duplicates (inverted: 100 - duplicates_per_100, clamped to 0-100)
    const duplicatesRate = behavioral?.duplicates_per_100_actions || 0;
    const lowDuplicates = Math.max(0, Math.min(100, 100 - duplicatesRate * 10));

    // Low wasted retries (inverted: 100 - retries_per_100, clamped to 0-100)
    const retriesRate = behavioral?.wasted_retries_per_100_calls || 0;
    const lowRetries = Math.max(0, Math.min(100, 100 - retriesRate * 5));

    // Efficiency - pass rate / avg complexity, normalized to 0-100
    const totalRuns = model.total_runs || 1;
    const efficiency = Math.min(100, safeSuccessRate * (50 / Math.max(10, totalRuns)) * 2);

    // Short name for display
    const shortName = model.name.split('/').pop()?.replace(/-/g, ' ').slice(0, 20) || model.name;

    radarData[0][shortName] = safeSuccessRate;
    radarData[1][shortName] = resilienceAuc;
    radarData[2][shortName] = lowDuplicates;
    radarData[3][shortName] = lowRetries;
    radarData[4][shortName] = efficiency;
  });

  // Get model names for rendering radars
  const modelNames = models.map(
    (m) => m.name.split('/').pop()?.replace(/-/g, ' ').slice(0, 20) || m.name
  );

  const CustomTooltip = ({ active, payload }: any) => {
    if (!active || !payload?.length) return null;

    const data = payload[0].payload as RadarDataPoint;

    return (
      <div className="bg-white border border-navy-200 rounded-lg p-3 shadow-lg">
        <p className="font-semibold text-navy-800 mb-2">{data.fullName}</p>
        <div className="space-y-1 text-sm">
          {payload.map((entry: any, index: number) => (
            <p key={entry.name} style={{ color: RADAR_COLORS[index % RADAR_COLORS.length] }}>
              {entry.name}: <span className="font-mono">{Number(entry.value).toFixed(1)}</span>
            </p>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="chart-container">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
        <h3 className="chart-title text-base sm:text-lg">Model Profile Comparison</h3>
        <MethodologyTooltip graphType="comparison" />
      </div>

      <div className="overflow-x-auto -mx-2 sm:mx-0">
        <div className="min-w-[400px] sm:min-w-0 flex justify-center">
          <ResponsiveContainer width="100%" height={height}>
            <RechartsRadarChart data={radarData} margin={{ top: 20, right: 30, bottom: 20, left: 30 }}>
              <PolarGrid stroke="#d9e2ec" />
              <PolarAngleAxis
                dataKey="metric"
                tick={{ fontFamily: 'IBM Plex Sans', fill: '#486581', fontSize: 12 }}
              />
              <PolarRadiusAxis
                angle={90}
                domain={[0, 100]}
                tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98', fontSize: 10 }}
                tickFormatter={(v) => `${v}`}
              />
              <Tooltip content={<CustomTooltip />} />

              {modelNames.map((name, index) => (
                <Radar
                  key={name}
                  name={name}
                  dataKey={name}
                  stroke={RADAR_COLORS[index % RADAR_COLORS.length]}
                  fill={RADAR_COLORS[index % RADAR_COLORS.length]}
                  fillOpacity={0.15}
                  strokeWidth={2}
                />
              ))}

              <Legend
                wrapperStyle={{ fontFamily: 'IBM Plex Sans', paddingTop: '20px' }}
              />
            </RechartsRadarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="mt-4 text-sm text-navy-500 border-t border-navy-100 pt-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
          <div><strong>Success:</strong> Perfect success rate (0-100%)</div>
          <div><strong>Resilience:</strong> ARS under stress (0-100)</div>
          <div><strong>Low Dupes:</strong> Fewer duplicate actions = better</div>
          <div><strong>Low Retries:</strong> Fewer wasted retries = better</div>
          <div><strong>Efficiency:</strong> Success relative to complexity</div>
        </div>
      </div>
    </div>
  );
}
