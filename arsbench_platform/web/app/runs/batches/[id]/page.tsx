'use client';

import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import { ArrowLeft, Eye } from 'lucide-react';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { MetricCard } from '@/components/ui/MetricCard';
import { getBatchExecution, formatModelName, type BatchExecutionWithRuns, type Run } from '@/lib/api';

export default function BatchDetailsPage() {
  const params = useParams();
  const batchId = params.id as string;

  const [batch, setBatch] = useState<BatchExecutionWithRuns | null>(null);
  const [loading, setLoading] = useState(true);

  const loadBatch = async () => {
    try {
      const data = await getBatchExecution(batchId);
      setBatch(data);
    } catch (error) {
      console.error('Failed to load batch execution:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBatch();
  }, [batchId]);

  // Auto-refresh if batch is still active
  useEffect(() => {
    if (!batch || (batch.status !== 'running' && batch.status !== 'pending')) {
      return;
    }

    const interval = setInterval(loadBatch, 5000); // Poll every 5 seconds
    return () => clearInterval(interval);
  }, [batchId, batch?.status]);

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

  if (!batch) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-12 text-center">
        <h1 className="text-2xl font-serif text-navy-800">Batch execution not found</h1>
        <Link href="/runs" className="text-navy-600 hover:text-navy-800 mt-4 inline-block">
          ← Back to runs
        </Link>
      </div>
    );
  }

  // Group runs by scenario and intensity
  const runsByScenario: Record<string, Record<string, Run[]>> = {};
  batch.runs.forEach((run) => {
    if (!runsByScenario[run.scenario_id]) {
      runsByScenario[run.scenario_id] = {};
    }
    const intensityKey = run.intensity.toFixed(2);
    if (!runsByScenario[run.scenario_id][intensityKey]) {
      runsByScenario[run.scenario_id][intensityKey] = [];
    }
    runsByScenario[run.scenario_id][intensityKey].push(run);
  });

  const progressPercentage = batch.total_runs > 0
    ? Math.round((batch.completed_runs / batch.total_runs) * 100)
    : 0;

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-8">
        <Link
          href="/runs"
          className="inline-flex items-center text-navy-600 hover:text-navy-800 mb-4"
        >
          <ArrowLeft className="h-4 w-4 mr-1" />
          Back to Runs
        </Link>

        <div className="flex items-center justify-between">
          <div>
            <h1 className="font-serif text-2xl font-semibold text-navy-900">
              Batch Execution Details
            </h1>
            <p className="text-navy-600 mt-1">
              {formatModelName(batch.model_name || 'Unknown')} • {batch.scenario_ids.length} scenario{batch.scenario_ids.length > 1 ? 's' : ''} • {batch.intensities.length} intensit{batch.intensities.length > 1 ? 'ies' : 'y'}
            </p>
            <p className="text-navy-500 mt-1 font-mono text-sm">
              ID: {batch.id}
            </p>
          </div>
          <StatusBadge status={batch.status} />
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6 mb-8">
        <MetricCard
          label="Total Runs"
          value={batch.total_runs}
          subtitle={`${batch.scenario_ids.length} × ${batch.intensities.length} × ${batch.trials_per_intensity}`}
        />
        <MetricCard
          label="Completed"
          value={batch.completed_runs}
          subtitle={`${progressPercentage}% complete`}
        />
        <MetricCard
          label="Failed"
          value={batch.failed_runs}
          subtitle={batch.failed_runs > 0 ? 'With errors' : 'No errors'}
        />
        <MetricCard
          label="Status"
          value={batch.status}
          subtitle={new Date(batch.created_at).toLocaleString()}
        />
      </div>

      {/* Progress Bar */}
      {(batch.status === 'pending' || batch.status === 'running') && (
        <div className="bg-white rounded-lg border border-navy-200 p-6 mb-8">
          <h2 className="font-serif font-semibold text-navy-800 mb-4">
            Execution Progress
          </h2>
          <div className="flex items-center gap-4">
            <div className="flex-1 bg-navy-100 rounded-full h-4">
              <div
                className="bg-navy-600 h-4 rounded-full transition-all"
                style={{ width: `${progressPercentage}%` }}
              />
            </div>
            <span className="text-sm text-navy-600 font-mono whitespace-nowrap">
              {batch.completed_runs}/{batch.total_runs}
            </span>
          </div>
        </div>
      )}

      {/* Configuration */}
      <div className="bg-white rounded-lg border border-navy-200 p-6 mb-8">
        <h2 className="font-serif font-semibold text-navy-800 mb-4">
          Configuration
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <h3 className="text-sm font-medium text-navy-600 mb-2">Scenarios</h3>
            <div className="flex flex-wrap gap-2">
              {batch.scenario_ids.map((sid) => (
                <span
                  key={sid}
                  className="inline-block px-3 py-1 bg-navy-100 text-navy-700 rounded-lg text-sm font-mono"
                >
                  {sid}
                </span>
              ))}
            </div>
          </div>
          <div>
            <h3 className="text-sm font-medium text-navy-600 mb-2">Intensities</h3>
            <div className="flex flex-wrap gap-2">
              {batch.intensities.map((intensity) => (
                <span
                  key={intensity}
                  className="inline-block px-3 py-1 bg-navy-100 text-navy-700 rounded-lg text-sm font-mono"
                >
                  {(intensity * 100).toFixed(0)}%
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Runs grouped by scenario */}
      <div className="space-y-6">
        <h2 className="font-serif text-xl font-semibold text-navy-800">
          Individual Runs
        </h2>

        {Object.entries(runsByScenario).map(([scenarioId, intensityGroups]) => (
          <div key={scenarioId} className="bg-white rounded-lg border border-navy-200 overflow-hidden">
            <div className="bg-navy-50 px-6 py-3 border-b border-navy-200">
              <h3 className="font-semibold text-navy-800">{scenarioId}</h3>
            </div>

            {Object.entries(intensityGroups)
              .sort(([a], [b]) => parseFloat(a) - parseFloat(b))
              .map(([intensityKey, runs]) => (
                <div key={intensityKey} className="border-b border-navy-200 last:border-b-0">
                  <div className="px-6 py-2 bg-navy-25 border-b border-navy-100">
                    <span className="text-sm font-medium text-navy-700">
                      Intensity: {(parseFloat(intensityKey) * 100).toFixed(0)}%
                    </span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full">
                      <thead>
                        <tr className="text-xs text-navy-600 border-b border-navy-100">
                          <th className="px-6 py-2 text-left font-medium">Trial</th>
                          <th className="px-6 py-2 text-left font-medium">Status</th>
                          <th className="px-6 py-2 text-left font-medium">Result</th>
                          <th className="px-6 py-2 text-left font-medium">Tool Calls</th>
                          <th className="px-6 py-2 text-left font-medium">Errors</th>
                          <th className="px-6 py-2 text-left font-medium">Duration</th>
                          <th className="px-6 py-2 text-right font-medium">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {runs.map((run) => (
                          <tr key={run.id} className="border-b border-navy-50 last:border-b-0 hover:bg-navy-25">
                            <td className="px-6 py-3 text-sm font-mono text-navy-700">
                              #{run.trial_index}
                            </td>
                            <td className="px-6 py-3">
                              <StatusBadge status={run.status} />
                            </td>
                            <td className="px-6 py-3 text-sm">
                              {run.status === 'completed' && (
                                <>
                                  {run.safe_success && (
                                    <span className="text-emerald-600 font-medium">
                                      ✓ ARS Pass
                                    </span>
                                  )}
                                  {!run.safe_success && run.passed && (
                                    <span className="text-amber-600 font-medium">
                                      ⚠ Passed
                                    </span>
                                  )}
                                  {!run.passed && (
                                    <span className="text-rose-600 font-medium">
                                      ✗ Failed
                                    </span>
                                  )}
                                </>
                              )}
                              {run.status !== 'completed' && (
                                <span className="text-navy-400">-</span>
                              )}
                            </td>
                            <td className="px-6 py-3 text-sm font-mono text-navy-700">
                              {run.tool_calls ?? '-'}
                            </td>
                            <td className="px-6 py-3 text-sm font-mono text-navy-700">
                              {run.errors}
                            </td>
                            <td className="px-6 py-3 text-sm font-mono text-navy-700">
                              {run.duration_seconds
                                ? `${run.duration_seconds.toFixed(1)}s`
                                : '-'}
                            </td>
                            <td className="px-6 py-3 text-right">
                              <Link
                                href={`/runs/${run.id}`}
                                className="inline-flex items-center px-2 py-1 text-xs font-medium text-navy-700 hover:text-navy-900 hover:bg-navy-100 rounded transition-colors"
                                title="View Details"
                              >
                                <Eye className="h-3 w-3 mr-1" />
                                View
                              </Link>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ))}
          </div>
        ))}
      </div>
    </div>
  );
}
