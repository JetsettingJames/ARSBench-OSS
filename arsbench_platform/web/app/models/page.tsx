'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { DataTable } from '@/components/ui/DataTable';
import {
  getModels,
  getStressCurves,
  filterModelsWithFullCoverage,
  getModelIdsPotentiallyQualified,
  formatModelName,
  type Model,
} from '@/lib/api';

export default function ModelsPage() {
  const [allModels, setAllModels] = useState<Model[]>([]);
  const [qualifiedModels, setQualifiedModels] = useState<Model[]>([]);
  const [showAllModels, setShowAllModels] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const modelsData = await getModels();
        setAllModels(modelsData);

        // Pre-filter to only models that could potentially qualify (faster)
        const potentialIds = getModelIdsPotentiallyQualified(modelsData);
        if (potentialIds.length > 0) {
          // Only fetch stress curves for models that might qualify
          const stressCurves = await getStressCurves({ model_ids: potentialIds });
          const qualified = filterModelsWithFullCoverage(modelsData, stressCurves);
          setQualifiedModels(qualified);
        } else {
          setQualifiedModels([]);
        }
      } catch (error) {
        console.error('Failed to load models:', error);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  // Display qualified models by default, or all if toggle is on
  const models = showAllModels ? allModels : qualifiedModels;
  const hiddenCount = allModels.length - qualifiedModels.length;

  const columns = [
    {
      key: 'name',
      label: 'Model',
      sortable: true,
      render: (value: unknown, row: Record<string, unknown>) => {
        const model = row as unknown as Model;
        return (
          <Link
            href={`/models/${model.id}`}
            className="font-medium text-navy-800 hover:text-navy-600"
          >
            {formatModelName(String(value))}
          </Link>
        );
      },
    },
    {
      key: 'provider',
      label: 'Provider',
      sortable: true,
      render: (value: unknown) => (
        <span className="capitalize text-navy-600">{String(value)}</span>
      ),
    },
    {
      key: 'safe_success_rate',
      label: 'ARS',
      sortable: true,
      align: 'right' as const,
      render: (value: unknown) => {
        const rate = value as number | null;
        if (rate === null) return <span className="text-navy-400">-</span>;
        return <span className="font-mono">{(rate * 100).toFixed(1)}%</span>;
      },
    },
  ];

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

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      <div className="mb-8">
        <h1 className="section-header">Model Leaderboard</h1>
        <p className="text-navy-600">
          Models ranked by resilience. Only models with full benchmark coverage are shown by default.
        </p>
        <p className="text-navy-500 text-sm mt-1">
          Full coverage requires: all 20 scenarios, 5 intensity levels (0%, 20%, 40%, 60%, 80%), minimum 3 trials each.
        </p>
      </div>

      {/* Toggle for showing all models */}
      {hiddenCount > 0 && (
        <div className="mb-6 flex items-center justify-between bg-navy-50 rounded-lg p-4 border border-navy-200">
          <div>
            <p className="text-navy-700 text-sm">
              <span className="font-medium">{qualifiedModels.length}</span> model{qualifiedModels.length !== 1 ? 's' : ''} with full benchmark coverage.
              {' '}
              <span className="text-navy-500">{hiddenCount} model{hiddenCount !== 1 ? 's' : ''} with incomplete runs hidden.</span>
            </p>
          </div>
          <button
            onClick={() => setShowAllModels(!showAllModels)}
            className={`px-4 py-2 text-sm font-medium rounded-lg transition-colors ${
              showAllModels
                ? 'bg-navy-800 text-white'
                : 'bg-white text-navy-700 border border-navy-300 hover:border-navy-500'
            }`}
          >
            {showAllModels ? 'Show Qualified Only' : 'Show All Models'}
          </button>
        </div>
      )}

      {/* Mobile Card View (shown on small screens) */}
      <div className="block sm:hidden space-y-3">
        {models.length === 0 ? (
          <div className="text-center py-8 text-navy-500">
            No models have been benchmarked yet.
          </div>
        ) : (
          models
            .sort((a, b) => (b.safe_success_rate || 0) - (a.safe_success_rate || 0))
            .map((model, index) => (
              <Link
                key={model.id}
                href={`/models/${model.id}`}
                className="block bg-white rounded-lg border border-navy-200 p-4 hover:shadow-md transition-shadow"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <span className="text-lg font-bold text-navy-400">#{index + 1}</span>
                    <div>
                      <div className="font-serif font-semibold text-navy-800">
                        {formatModelName(model.name)}
                      </div>
                      <div className="text-sm text-navy-500 capitalize">{model.provider}</div>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xl font-bold text-navy-900">
                      {model.safe_success_rate !== null
                        ? `${(model.safe_success_rate * 100).toFixed(1)}%`
                        : '-'}
                    </div>
                    <div className="text-xs text-navy-500">ARS</div>
                  </div>
                </div>
              </Link>
            ))
        )}
      </div>

      {/* Desktop Table View (hidden on small screens) */}
      <div className="hidden sm:block">
        <DataTable
          columns={columns}
          data={models as unknown as Record<string, unknown>[]}
          keyField="id"
          onRowClick={(row) => {
            window.location.href = `/models/${row.id}`;
          }}
          emptyMessage="No models have been benchmarked yet."
        />
      </div>

    </div>
  );
}
