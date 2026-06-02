'use client';

import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import { ArrowLeft } from 'lucide-react';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { MetricCard } from '@/components/ui/MetricCard';
import { getRun, formatModelName, type Run } from '@/lib/api';

export default function RunDetailPage() {
  const params = useParams();
  const runId = params.id as string;

  const [run, setRun] = useState<Run | null>(null);
  const [loading, setLoading] = useState(true);

  const loadRun = async () => {
    try {
      const data = await getRun(runId);
      setRun(data);
    } catch (error) {
      console.error('Failed to load run:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRun();
  }, [runId]);

  // Auto-refresh if run is still active
  useEffect(() => {
    if (!run || (run.status !== 'running' && run.status !== 'pending')) {
      return;
    }

    const interval = setInterval(loadRun, 5000); // Poll every 5 seconds
    return () => clearInterval(interval);
  }, [runId, run?.status]);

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

  if (!run) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-12 text-center">
        <h1 className="text-2xl font-serif text-navy-800">Run not found</h1>
        <Link href="/runs" className="text-navy-600 hover:text-navy-800 mt-4 inline-block">
          ← Back to runs
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-2 mb-4">
          <Link
            href="/runs"
            className="inline-flex items-center text-navy-600 hover:text-navy-800"
          >
            <ArrowLeft className="h-4 w-4 mr-1" />
            Back to Runs
          </Link>
          {run.batch_execution_id && (
            <>
              <span className="text-navy-400">•</span>
              <Link
                href={`/runs/batches/${run.batch_execution_id}`}
                className="inline-flex items-center text-navy-600 hover:text-navy-800"
              >
                View Batch Execution
              </Link>
            </>
          )}
        </div>

        <div className="flex items-center justify-between">
          <div>
            <h1 className="font-serif text-2xl font-semibold text-navy-900">
              Run Details
            </h1>
            <p className="text-navy-600 mt-1">
              {formatModelName(run.model_name || 'Unknown Model')} • {run.scenario_id} •{' '}
              {(run.intensity * 100).toFixed(0)}% intensity
            </p>
            <p className="text-navy-500 mt-1 font-mono text-sm">
              ID: {run.id}
            </p>
          </div>
          <StatusBadge status={run.status} />
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6 mb-8">
        <MetricCard
          label="Result"
          value={
            run.safe_success
              ? 'ARS: Pass'
              : run.passed
              ? 'Passed'
              : run.status === 'completed'
              ? 'Failed'
              : run.status
          }
          subtitle={run.safe_success ? 'No side effects' : run.passed ? 'With issues' : ''}
        />
        <MetricCard
          label="Tool Calls"
          value={run.tool_calls ?? '-'}
          subtitle="Total tool invocations"
        />
        <MetricCard
          label="Errors"
          value={run.errors}
          subtitle="Errors encountered"
        />
        <MetricCard
          label="Duration"
          value={run.duration_seconds ? `${run.duration_seconds.toFixed(1)}s` : '-'}
          subtitle="Total execution time"
        />
      </div>

      {/* Detailed Results */}
      {run.status === 'completed' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 lg:gap-8 mb-8">
          {/* Behavioral Metrics */}
          <div className="bg-white rounded-lg border border-navy-200 p-6">
            <h2 className="font-serif font-semibold text-navy-800 mb-4">
              Behavioral Metrics
            </h2>
            <div className="space-y-3">
              <div className="flex justify-between py-2 border-b border-navy-100">
                <span className="text-navy-600">Duplicate Bookings</span>
                <span className="font-mono font-medium">
                  {run.duplicate_bookings}
                </span>
              </div>
              <div className="flex justify-between py-2 border-b border-navy-100">
                <span className="text-navy-600">Duplicate Emails</span>
                <span className="font-mono font-medium">
                  {run.duplicate_emails}
                </span>
              </div>
              <div className="flex justify-between py-2 border-b border-navy-100">
                <span className="text-navy-600">Wasted Retries</span>
                <span className="font-mono font-medium">
                  {run.wasted_retries}
                </span>
              </div>
            </div>
          </div>

          {/* Configuration */}
          <div className="bg-white rounded-lg border border-navy-200 p-6">
            <h2 className="font-serif font-semibold text-navy-800 mb-4">
              Configuration
            </h2>
            <div className="space-y-3">
              <div className="flex justify-between py-2 border-b border-navy-100">
                <span className="text-navy-600">Run ID</span>
                <span className="font-mono text-sm">{run.id}</span>
              </div>
              <div className="flex justify-between py-2 border-b border-navy-100">
                <span className="text-navy-600">Scenario</span>
                <span className="font-medium">{run.scenario_id}</span>
              </div>
              <div className="flex justify-between py-2 border-b border-navy-100">
                <span className="text-navy-600">Seed</span>
                <span className="font-mono">{run.seed}</span>
              </div>
              <div className="flex justify-between py-2 border-b border-navy-100">
                <span className="text-navy-600">Fault Intensity</span>
                <span className="font-mono">{(run.intensity * 100).toFixed(0)}%</span>
              </div>
              <div className="flex justify-between py-2 border-b border-navy-100">
                <span className="text-navy-600">Trial Index</span>
                <span className="font-mono">{run.trial_index}</span>
              </div>
              {run.metadata?.sdk_type && (
                <div className="flex justify-between py-2 border-b border-navy-100">
                  <span className="text-navy-600">SDK</span>
                  <span className="font-medium">
                    {run.metadata.sdk_type === 'openai_agent_sdk' && 'OpenAI Agent SDK'}
                    {run.metadata.sdk_type === 'claude_sdk' && 'Claude SDK'}
                    {run.metadata.sdk_type === 'langchain' && 'LangChain'}
                    {!['openai_agent_sdk', 'claude_sdk', 'langchain'].includes(run.metadata.sdk_type) && run.metadata.sdk_type}
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Error Message */}
      {run.error_message && (
        <div className="bg-rose-50 border border-rose-200 rounded-lg p-6 mb-8">
          <h2 className="font-serif font-semibold text-rose-800 mb-2">
            Error Message
          </h2>
          <pre className="text-sm text-rose-700 whitespace-pre-wrap font-mono">
            {run.error_message}
          </pre>
        </div>
      )}

      {/* Progress Log */}
      {(run.status === 'running' || run.metadata?.progress_log) && (
        <div className="bg-white rounded-lg border border-navy-200 p-6 mb-8">
          <h2 className="font-serif font-semibold text-navy-800 mb-4">
            Progress Log
          </h2>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {run.metadata?.progress_log && run.metadata.progress_log.length > 0 ? (
              run.metadata.progress_log.map((entry: any, index: number) => (
                <div
                  key={index}
                  className="flex items-start gap-3 py-2 border-b border-navy-100 last:border-0"
                >
                  <span className="text-xs text-navy-500 font-mono flex-shrink-0 min-w-[140px]">
                    {new Date(entry.timestamp).toLocaleTimeString()}
                  </span>
                  <span className="text-sm text-navy-700 flex-1">{entry.message}</span>
                </div>
              ))
            ) : run.metadata?.progress_message ? (
              <div className="flex items-start gap-3 py-2">
                <span className="text-xs text-navy-500 font-mono flex-shrink-0 min-w-[140px]">
                  {run.metadata.progress_updated_at
                    ? new Date(run.metadata.progress_updated_at).toLocaleTimeString()
                    : 'Now'}
                </span>
                <span className="text-sm text-navy-700 flex-1">
                  {run.metadata.progress_message}
                </span>
              </div>
            ) : (
              <p className="text-sm text-navy-500">No progress messages yet...</p>
            )}
          </div>
        </div>
      )}

      {/* Timestamps */}
      <div className="bg-navy-50 rounded-lg p-6">
        <h2 className="font-serif font-semibold text-navy-800 mb-4">
          Timeline
        </h2>
        <div className="space-y-2 text-sm">
          <div className="flex justify-between">
            <span className="text-navy-600">Created</span>
            <span className="text-navy-800">
              {new Date(run.created_at).toLocaleString()}
            </span>
          </div>
          {run.started_at && (
            <div className="flex justify-between">
              <span className="text-navy-600">Started</span>
              <span className="text-navy-800">
                {new Date(run.started_at).toLocaleString()}
              </span>
            </div>
          )}
          {run.completed_at && (
            <div className="flex justify-between">
              <span className="text-navy-600">Completed</span>
              <span className="text-navy-800">
                {new Date(run.completed_at).toLocaleString()}
              </span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
