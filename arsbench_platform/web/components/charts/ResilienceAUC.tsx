'use client';

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts';
import { MethodologyTooltip } from '@/components/ui/MethodologyTooltip';

interface ResilienceAUCChartProps {
  data: Array<{
    model_name: string;
    resilience_auc: number;
    provider?: string;
  }>;
  title?: string;
  height?: number;
}

// Color scale based on AUC value
function getBarColor(auc: number): string {
  if (auc >= 0.85) return '#059669'; // emerald - highly resilient
  if (auc >= 0.70) return '#d97706'; // amber - moderate
  return '#e11d48'; // rose - fragile
}

export function ResilienceAUCChart({
  data,
  title = 'ARS Comparison',
  height = 300,
}: ResilienceAUCChartProps) {
  // Sort by AUC descending
  const sortedData = [...data].sort((a, b) => b.resilience_auc - a.resilience_auc);

  return (
    <div className="chart-container">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
        <h3 className="chart-title text-base sm:text-lg">{title}</h3>
        <MethodologyTooltip graphType="resilience_auc" />
      </div>

      <div className="overflow-x-auto -mx-2 sm:mx-0">
        <div className="min-w-[400px] sm:min-w-0">
          <ResponsiveContainer width="100%" height={height}>
        <BarChart
          data={sortedData}
          layout="vertical"
          margin={{ top: 5, right: 30, left: 100, bottom: 5 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#d9e2ec" />
          <XAxis
            type="number"
            domain={[0, 1]}
            tickFormatter={(value) => value.toFixed(2)}
            tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98' }}
          />
          <YAxis
            type="category"
            dataKey="model_name"
            tick={{ fontFamily: 'IBM Plex Sans', fill: '#486581' }}
            width={90}
          />
          <Tooltip
            formatter={(value: number) => [value.toFixed(3), 'ARS']}
            contentStyle={{
              fontFamily: 'IBM Plex Sans',
              backgroundColor: 'white',
              border: '1px solid #bcccdc',
              borderRadius: '8px',
            }}
          />
          <Bar dataKey="resilience_auc" name="ARS" radius={[0, 4, 4, 0]}>
            {sortedData.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={getBarColor(entry.resilience_auc)} />
            ))}
          </Bar>
        </BarChart>
        </ResponsiveContainer>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center justify-center gap-4 sm:gap-6 mt-4 text-xs sm:text-sm">
        <div className="flex items-center space-x-2">
          <div className="w-4 h-4 rounded" style={{ backgroundColor: '#059669' }} />
          <span className="text-navy-600">Highly Resilient (≥0.85)</span>
        </div>
        <div className="flex items-center space-x-2">
          <div className="w-4 h-4 rounded" style={{ backgroundColor: '#d97706' }} />
          <span className="text-navy-600">Moderate (0.70-0.85)</span>
        </div>
        <div className="flex items-center space-x-2">
          <div className="w-4 h-4 rounded" style={{ backgroundColor: '#e11d48' }} />
          <span className="text-navy-600">Fragile (&lt;0.70)</span>
        </div>
      </div>
    </div>
  );
}
