'use client';

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ErrorBar,
} from 'recharts';
import { MethodologyTooltip } from '@/components/ui/MethodologyTooltip';
import type { StressCurve as StressCurveData } from '@/lib/api';

interface StressCurveChartProps {
  data: StressCurveData[];
  title?: string;
  showSafeSuccess?: boolean;
  height?: number;
}

// Academic color palette
const COLORS = [
  '#1e3a5f', // navy-900
  '#d97706', // amber
  '#059669', // emerald
  '#e11d48', // rose
  '#7c3aed', // violet
  '#0891b2', // cyan
];

export function StressCurveChart({
  data,
  title = 'Stress Curve: Success Rate vs Fault Intensity',
  showSafeSuccess = true,
  height = 400,
}: StressCurveChartProps) {
  // Transform data for recharts
  const chartData = transformData(data, showSafeSuccess);

  return (
    <div className="chart-container">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
        <h3 className="chart-title text-base sm:text-lg">{title}</h3>
        <MethodologyTooltip graphType="stress_curve" />
      </div>

      <div className="overflow-x-auto -mx-2 sm:mx-0">
        <div className="min-w-[600px] sm:min-w-0">
          <ResponsiveContainer width="100%" height={height}>
        <LineChart
          data={chartData}
          margin={{ top: 5, right: 30, left: 20, bottom: 25 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#d9e2ec" />
          <XAxis
            dataKey="intensity"
            tickFormatter={(value) => `${Math.round(value * 100)}%`}
            label={{
              value: 'Fault Intensity',
              position: 'insideBottom',
              offset: -15,
              style: { fontFamily: 'IBM Plex Sans', fill: '#486581' },
            }}
            tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98' }}
          />
          <YAxis
            domain={[0, 1]}
            tickFormatter={(value) => `${Math.round(value * 100)}%`}
            label={{
              value: 'Success Rate',
              angle: -90,
              position: 'insideLeft',
              style: { fontFamily: 'IBM Plex Sans', fill: '#486581' },
            }}
            tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98' }}
          />
          <Tooltip
            formatter={(value: number, name: string) => [
              `${(value * 100).toFixed(1)}%`,
              name,
            ]}
            labelFormatter={(label) => `Intensity: ${Math.round(label * 100)}%`}
            contentStyle={{
              fontFamily: 'IBM Plex Sans',
              backgroundColor: 'white',
              border: '1px solid #bcccdc',
              borderRadius: '8px',
            }}
          />
          <Legend
            wrapperStyle={{ fontFamily: 'IBM Plex Sans', paddingTop: '20px' }}
          />

          {/* Success rate lines for each model */}
          {data.map((curve, index) => (
            <Line
              key={`${curve.model_name}-success`}
              type="monotone"
              dataKey={`${curve.model_name}_success`}
              name={`${curve.model_name} (Pass)`}
              stroke={COLORS[index % COLORS.length]}
              strokeWidth={2}
              dot={{ r: 4 }}
              activeDot={{ r: 6 }}
            />
          ))}

          {/* Safe success rate lines (dashed) */}
          {showSafeSuccess &&
            data.map((curve, index) => (
              <Line
                key={`${curve.model_name}-safe`}
                type="monotone"
                dataKey={`${curve.model_name}_safe`}
                name={`${curve.model_name} (ARS)`}
                stroke={COLORS[index % COLORS.length]}
                strokeWidth={2}
                strokeDasharray="5 5"
                dot={{ r: 3 }}
              />
            ))}
        </LineChart>
        </ResponsiveContainer>
        </div>
      </div>

      {/* Legend explanation */}
      <div className="mt-4 text-sm text-navy-500 border-t border-navy-100 pt-4">
        <p>
          <strong>Pass Rate:</strong> Task completed successfully (solid line)
        </p>
        {showSafeSuccess && (
          <p>
            <strong>ARS:</strong> Passed without duplicates or false claims (dashed line)
          </p>
        )}
      </div>
    </div>
  );
}

function transformData(curves: StressCurveData[], includeSafe: boolean) {
  // Get all unique intensities
  const intensities = new Set<number>();
  curves.forEach((curve) => {
    curve.points.forEach((point) => {
      intensities.add(point.intensity);
    });
  });

  // Sort intensities
  const sortedIntensities = Array.from(intensities).sort((a, b) => a - b);

  // Create chart data
  return sortedIntensities.map((intensity) => {
    const dataPoint: Record<string, number> = { intensity };

    curves.forEach((curve) => {
      const point = curve.points.find((p) => p.intensity === intensity);
      if (point) {
        dataPoint[`${curve.model_name}_success`] = point.success_rate;
        if (includeSafe) {
          dataPoint[`${curve.model_name}_safe`] = point.safe_success_rate;
        }
      }
    });

    return dataPoint;
  });
}
