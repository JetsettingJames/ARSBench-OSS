'use client';

import { useState } from 'react';
import {
  ComposedChart,
  Area,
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

interface AreaStressCurveProps {
  data: StressCurveData[];
  title?: string;
  showErrorBars?: boolean;
  showAreaFill?: boolean;
  height?: number;
}

// Academic color palette
const COLORS = [
  { stroke: '#1e3a5f', fill: '#1e3a5f' },
  { stroke: '#ea580c', fill: '#ea580c' },
  { stroke: '#059669', fill: '#059669' },
  { stroke: '#e11d48', fill: '#e11d48' },
  { stroke: '#7c3aed', fill: '#7c3aed' },
  { stroke: '#0891b2', fill: '#0891b2' },
];

interface ChartDataPoint {
  intensity: number;
  [key: string]: number | [number, number];
}

export function AreaStressCurveChart({
  data,
  title = 'Stress Curve with AUC Visualization',
  showErrorBars = true,
  showAreaFill = true,
  height = 400,
}: AreaStressCurveProps) {
  const [areaVisible, setAreaVisible] = useState(showAreaFill);
  const [errorsVisible, setErrorsVisible] = useState(showErrorBars);

  // Transform data for recharts
  const chartData = transformData(data);

  return (
    <div className="chart-container">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
        <h3 className="chart-title text-base sm:text-lg">{title}</h3>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-1.5 text-xs text-navy-600 cursor-pointer">
            <input
              type="checkbox"
              checked={areaVisible}
              onChange={(e) => setAreaVisible(e.target.checked)}
              className="rounded border-navy-300 text-navy-600 focus:ring-navy-500"
            />
            Show Area
          </label>
          <label className="flex items-center gap-1.5 text-xs text-navy-600 cursor-pointer">
            <input
              type="checkbox"
              checked={errorsVisible}
              onChange={(e) => setErrorsVisible(e.target.checked)}
              className="rounded border-navy-300 text-navy-600 focus:ring-navy-500"
            />
            Error Bars
          </label>
          <MethodologyTooltip graphType="stress_curve" />
        </div>
      </div>

      <div className="overflow-x-auto -mx-2 sm:mx-0">
        <div className="min-w-[600px] sm:min-w-0">
          <ResponsiveContainer width="100%" height={height}>
            <ComposedChart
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
                  name.replace('_safe', ' (ARS)').replace('_success', ' (Pass Rate)'),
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

              {/* Area fills for AUC visualization */}
              {areaVisible &&
                data.map((curve, index) => (
                  <Area
                    key={`${curve.model_name}-area`}
                    type="monotone"
                    dataKey={`${curve.model_name}_safe`}
                    name={`${curve.model_name} Score Area`}
                    stroke="none"
                    fill={COLORS[index % COLORS.length].fill}
                    fillOpacity={0.15}
                  />
                ))}

              {/* Success rate lines with error bars */}
              {data.map((curve, index) => (
                <Line
                  key={`${curve.model_name}-success`}
                  type="monotone"
                  dataKey={`${curve.model_name}_success`}
                  name={`${curve.model_name} (Pass)`}
                  stroke={COLORS[index % COLORS.length].stroke}
                  strokeWidth={2}
                  dot={{ r: 4 }}
                  activeDot={{ r: 6 }}
                >
                  {errorsVisible && (
                    <ErrorBar
                      dataKey={`${curve.model_name}_error`}
                      width={4}
                      strokeWidth={1.5}
                      stroke={COLORS[index % COLORS.length].stroke}
                    />
                  )}
                </Line>
              ))}

              {/* Safe success rate lines (dashed) with error bars */}
              {data.map((curve, index) => (
                <Line
                  key={`${curve.model_name}-safe`}
                  type="monotone"
                  dataKey={`${curve.model_name}_safe`}
                  name={`${curve.model_name} (ARS)`}
                  stroke={COLORS[index % COLORS.length].stroke}
                  strokeWidth={2}
                  strokeDasharray="5 5"
                  dot={{ r: 3 }}
                >
                  {errorsVisible && (
                    <ErrorBar
                      dataKey={`${curve.model_name}_safe_error`}
                      width={4}
                      strokeWidth={1.5}
                      stroke={COLORS[index % COLORS.length].stroke}
                    />
                  )}
                </Line>
              ))}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Legend explanation */}
      <div className="mt-4 text-sm text-navy-500 border-t border-navy-100 pt-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <p><strong>Pass Rate (solid):</strong> Task completed successfully</p>
          <p><strong>ARS (dashed):</strong> Passed without side effects</p>
          {areaVisible && (
            <p><strong>Shaded Area:</strong> Visualizes ARS (area under curve)</p>
          )}
          {errorsVisible && (
            <p><strong>Error Bars:</strong> Standard error from {data[0]?.points[0]?.trials || 'N'} trials</p>
          )}
        </div>
      </div>

      {/* AUC Values */}
      <div className="mt-4 flex flex-wrap gap-4">
        {data.map((curve, index) => (
          <div
            key={curve.model_name}
            className="flex items-center gap-2 text-sm"
          >
            <div
              className="w-3 h-3 rounded-full"
              style={{ backgroundColor: COLORS[index % COLORS.length].stroke }}
            />
            <span className="text-navy-700">{curve.model_name}:</span>
            <span className="font-mono font-medium text-navy-900">
              Score = {curve.resilience_auc.toFixed(3)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

function transformData(curves: StressCurveData[]): ChartDataPoint[] {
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
    const dataPoint: ChartDataPoint = { intensity };

    curves.forEach((curve) => {
      const point = curve.points.find((p) => p.intensity === intensity);
      if (point) {
        dataPoint[`${curve.model_name}_success`] = point.success_rate;
        dataPoint[`${curve.model_name}_safe`] = point.safe_success_rate;

        // Error bars need [low, high] relative to value
        const stdError = point.std_error || 0;
        dataPoint[`${curve.model_name}_error`] = [stdError, stdError] as [number, number];
        dataPoint[`${curve.model_name}_safe_error`] = [stdError, stdError] as [number, number];
      }
    });

    return dataPoint;
  });
}
