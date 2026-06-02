'use client';

import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import { ArrowLeft } from 'lucide-react';
import Link from 'next/link';
import { MetricCard } from '@/components/ui/MetricCard';
import {
  getModel,
  getRuns,
  formatModelName,
  type Model,
  type Run,
} from '@/lib/api';

export default function ModelDetailPage() {
  const params = useParams();
  const modelId = params.id as string;

  const [model, setModel] = useState<Model | null>(null);
  const [recentRuns, setRecentRuns] = useState<Run[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [modelData, runsData] = await Promise.all([
          getModel(modelId),
          getRuns({ model_id: modelId, page_size: 10 }),
        ]);
        setModel(modelData);
        setRecentRuns(runsData.items);
      } catch (error) {
        console.error('Failed to load model data:', error);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [modelId]);

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-12">
        <div className="animate-pulse space-y-8">
          <div className="h-8 bg-navy-200 rounded w-1/4"></div>
          <div className="grid grid-cols-4 gap-6">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-32 bg-navy-200 rounded"></div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (!model) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-12 text-center">
        <h1 className="text-2xl font-serif text-navy-800">Model not found</h1>
        <Link href="/models" className="text-navy-600 hover:text-navy-800 mt-4 inline-block">
          ← Back to models
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-8">
        <Link
          href="/models"
          className="inline-flex items-center text-navy-600 hover:text-navy-800 mb-4"
        >
          <ArrowLeft className="h-4 w-4 mr-1" />
          Back to Models
        </Link>
        
        <div className="flex items-center justify-between">
          <div>
            <h1 className="font-serif text-3xl font-semibold text-navy-900">
              {formatModelName(model.name)}
            </h1>
            <p className="text-navy-600 mt-1">
              Provider: <span className="capitalize">{model.provider}</span>
              {model.version && ` • Version: ${model.version}`}
            </p>
          </div>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6 mb-8">
        <MetricCard
          label="ARS"
          value={model.safe_success_rate ? `${(model.safe_success_rate * 100).toFixed(1)}%` : '-'}
          subtitle="Passed without side effects"
          methodologyType="safe_success"
        />
      </div>

      {/* Recent Runs Table */}
      <div className="bg-white rounded-lg border border-navy-200 overflow-hidden">
        <div className="px-6 py-4 border-b border-navy-100">
          <h2 className="font-serif text-lg font-semibold text-navy-800">
            Recent Runs
          </h2>
        </div>
        
        <div className="table-wrapper">
          <table className="data-table">
            <thead className="bg-navy-50">
              <tr>
                <th>Scenario</th>
                <th>Intensity</th>
                <th>Status</th>
                <th>Tool Calls</th>
                <th>Duration</th>
                <th>Date</th>
              </tr>
            </thead>
            <tbody>
              {recentRuns.map((run) => (
                <tr key={run.id}>
                  <td className="font-medium">{run.scenario_id}</td>
                  <td>{(run.intensity * 100).toFixed(0)}%</td>
                  <td>
                    {run.passed === true && (
                      <span className="text-emerald-600">✓ Passed</span>
                    )}
                    {run.passed === false && (
                      <span className="text-rose-600">✗ Failed</span>
                    )}
                    {run.passed === null && (
                      <span className="text-navy-400">Pending</span>
                    )}
                  </td>
                  <td className="font-mono">{run.tool_calls ?? '-'}</td>
                  <td className="font-mono">
                    {run.duration_seconds ? `${run.duration_seconds.toFixed(1)}s` : '-'}
                  </td>
                  <td className="text-navy-500">
                    {new Date(run.created_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
              {recentRuns.length === 0 && (
                <tr>
                  <td colSpan={6} className="text-center text-navy-500 py-8">
                    No runs yet for this model
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
