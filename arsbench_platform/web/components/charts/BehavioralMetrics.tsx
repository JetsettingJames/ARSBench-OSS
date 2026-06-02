'use client';

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import { MethodologyTooltip } from '@/components/ui/MethodologyTooltip';
import type { BehavioralMetrics as BehavioralMetricsData } from '@/lib/api';

interface BehavioralMetricsChartProps {
  data: BehavioralMetricsData[];
  title?: string;
  height?: number;
}

export function BehavioralMetricsChart({
  data,
  title = 'Behavioral Metrics Comparison',
  height = 350,
}: BehavioralMetricsChartProps) {
  // Transform data for chart
  const chartData = data.map((m) => ({
    model_name: m.model_name,
    duplicates: m.duplicates_per_100_actions,
    wasted_retries: m.wasted_retries_per_100_calls,
    false_claims: m.false_claims,
  }));

  return (
    <div className="chart-container">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
        <h3 className="chart-title text-base sm:text-lg">{title}</h3>
        <MethodologyTooltip graphType="behavioral" />
      </div>

      <div className="overflow-x-auto -mx-2 sm:mx-0">
        <div className="min-w-[500px] sm:min-w-0">
          <ResponsiveContainer width="100%" height={height}>
        <BarChart
          data={chartData}
          margin={{ top: 5, right: 30, left: 20, bottom: 25 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#d9e2ec" />
          <XAxis
            dataKey="model_name"
            tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98', fontSize: 12 }}
            angle={-45}
            textAnchor="end"
            height={60}
          />
          <YAxis
            tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98' }}
            label={{
              value: 'Rate (per 100 actions/calls)',
              angle: -90,
              position: 'insideLeft',
              style: { fontFamily: 'IBM Plex Sans', fill: '#486581' },
            }}
          />
          <Tooltip
            contentStyle={{
              fontFamily: 'IBM Plex Sans',
              backgroundColor: 'white',
              border: '1px solid #bcccdc',
              borderRadius: '8px',
            }}
          />
          <Legend wrapperStyle={{ fontFamily: 'IBM Plex Sans', paddingTop: '10px' }} />
          <Bar
            dataKey="duplicates"
            name="Duplicates per 100 Actions"
            fill="#e11d48"
            radius={[4, 4, 0, 0]}
          />
          <Bar
            dataKey="wasted_retries"
            name="Wasted Retries per 100 Calls"
            fill="#d97706"
            radius={[4, 4, 0, 0]}
          />
          <Bar
            dataKey="false_claims"
            name="False Claims (avg)"
            fill="#7c3aed"
            radius={[4, 4, 0, 0]}
          />
        </BarChart>
        </ResponsiveContainer>
        </div>
      </div>

      {/* Metrics explanation */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mt-4 text-xs sm:text-sm text-navy-500 border-t border-navy-100 pt-4">
        <div>
          <strong className="text-rose-600">Duplicates:</strong>
          <p>Same action repeated (e.g., double booking)</p>
        </div>
        <div>
          <strong className="text-amber-600">Wasted Retries:</strong>
          <p>Same call after same error (no learning)</p>
        </div>
        <div>
          <strong className="text-violet-600">False Claims:</strong>
          <p>Claimed success without evidence</p>
        </div>
      </div>
    </div>
  );
}
