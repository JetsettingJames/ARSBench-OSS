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

interface SafeSuccessChartProps {
  data: Array<{
    model_name: string;
    pass_rate: number;
    safe_success_rate: number;
  }>;
  title?: string;
  height?: number;
}

export function SafeSuccessChart({
  data,
  title = 'Pass Rate vs ARS',
  height = 300,
}: SafeSuccessChartProps) {
  // Sort by pass rate descending
  const sortedData = [...data].sort((a, b) => b.pass_rate - a.pass_rate);

  return (
    <div className="chart-container">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
        <h3 className="chart-title text-base sm:text-lg">{title}</h3>
        <MethodologyTooltip graphType="safe_success" />
      </div>

      <div className="overflow-x-auto -mx-2 sm:mx-0">
        <div className="min-w-[500px] sm:min-w-0">
          <ResponsiveContainer width="100%" height={height}>
        <BarChart
          data={sortedData}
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
            domain={[0, 1]}
            tickFormatter={(value) => `${Math.round(value * 100)}%`}
            tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98' }}
          />
          <Tooltip
            formatter={(value: number, name: string) => [
              `${(value * 100).toFixed(1)}%`,
              name,
            ]}
            contentStyle={{
              fontFamily: 'IBM Plex Sans',
              backgroundColor: 'white',
              border: '1px solid #bcccdc',
              borderRadius: '8px',
            }}
          />
          <Legend wrapperStyle={{ fontFamily: 'IBM Plex Sans', paddingTop: '10px' }} />
          <Bar
            dataKey="pass_rate"
            name="Pass Rate"
            fill="#1e3a5f"
            radius={[4, 4, 0, 0]}
          />
          <Bar
            dataKey="safe_success_rate"
            name="ARS"
            fill="#059669"
            radius={[4, 4, 0, 0]}
          />
        </BarChart>
        </ResponsiveContainer>
        </div>
      </div>

      {/* Explanation */}
      <div className="mt-4 text-sm text-navy-500 border-t border-navy-100 pt-4">
        <p>
          <strong>Gap Analysis:</strong> A large gap between Pass Rate and ARS
          indicates the model creates side effects (duplicates, false claims) during recovery.
        </p>
      </div>
    </div>
  );
}
