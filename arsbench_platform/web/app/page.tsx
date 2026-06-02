'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowRight, BarChart3, FlaskConical, TrendingUp, Info, Trophy } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import {
  getModels,
  getStressCurves,
  isDemoMode,
  filterModelsWithFullCoverage,
  getModelIdsPotentiallyQualified,
  formatModelName,
  type Model,
  type StressCurve,
} from '@/lib/api';

export default function DashboardPage() {
  const [allModels, setAllModels] = useState<Model[]>([]);
  const [qualifiedModels, setQualifiedModels] = useState<Model[]>([]);
  const [loading, setLoading] = useState(true);
  const isDemo = isDemoMode();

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
        console.error('Failed to load dashboard data:', error);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  // Use qualified models (with full benchmark coverage) for display
  const models = qualifiedModels;

  const avgPerfectSuccess = models.length > 0
    ? models.reduce((sum, m) => sum + (m.safe_success_rate || 0), 0) / models.filter(m => m.safe_success_rate !== null).length
    : 0;

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-12">
        <div className="animate-pulse space-y-8">
          <div className="h-8 bg-navy-200 rounded w-1/3"></div>
          <div className="grid grid-cols-4 gap-6">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-32 bg-navy-200 rounded"></div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      {/* Demo Mode Banner */}
      {isDemo && (
        <div className="mb-6 bg-amber-50 border border-amber-200 rounded-lg p-4 flex items-start gap-3">
          <Info className="h-5 w-5 text-amber-600 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-amber-800 font-medium text-sm">Demo Mode</p>
            <p className="text-amber-700 text-sm mt-0.5">
              Showing sample data. Connect to a backend API to see live benchmark results.
            </p>
          </div>
        </div>
      )}

      {/* Hero Section */}
      <div className="relative overflow-hidden bg-gradient-to-br from-navy-900 via-navy-800 to-navy-900 rounded-2xl p-8 sm:p-12 mb-8">
        {/* Background pattern */}
        <div className="absolute inset-0 opacity-10">
          <div className="absolute inset-0" style={{
            backgroundImage: `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.4'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`,
          }} />
        </div>

        <div className="relative z-10">
          <div className="flex items-center gap-2 mb-4">
            <span className="px-3 py-1 bg-emerald-500/20 text-emerald-300 text-xs font-medium rounded-full">
              Live Benchmark
            </span>
            <span className="px-3 py-1 bg-navy-700 text-navy-300 text-xs font-medium rounded-full">
              {models.length} Models Tested
            </span>
          </div>

          <h1 className="font-serif text-3xl sm:text-4xl lg:text-5xl font-bold text-white mb-4">
            Agent Resilience<br />
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-emerald-400 to-cyan-400">
              Stress Benchmark
            </span>
          </h1>

          <p className="text-navy-300 text-lg max-w-xl mb-8">
            Measuring how AI agents handle real-world failures through systematic stress testing.
            See which models stay reliable under pressure.
          </p>

          <div className="flex flex-wrap gap-4">
            <Link
              href="/compare"
              className="inline-flex items-center px-6 py-3 bg-white text-navy-900 font-semibold rounded-lg hover:bg-navy-50 transition-colors"
            >
              Compare Models
              <ArrowRight className="ml-2 h-4 w-4" />
            </Link>
            <Link
              href="/methodology"
              className="inline-flex items-center px-6 py-3 bg-navy-700 text-white font-semibold rounded-lg hover:bg-navy-600 transition-colors"
            >
              Learn Methodology
            </Link>
          </div>
        </div>

        {/* Stats overlay */}
        <div className="absolute bottom-0 right-0 hidden lg:block p-8">
          <div className="text-right">
            <div className="text-5xl font-bold text-white/90">
              {avgPerfectSuccess > 0 ? `${(avgPerfectSuccess * 100).toFixed(0)}%` : '-'}
            </div>
            <div className="text-navy-400 text-sm">Avg ARS</div>
          </div>
        </div>
      </div>

      {/* Top Performers */}
      {models.length > 0 && (
        <div className="mb-8">
          <h2 className="font-serif text-xl font-semibold text-navy-800 mb-4 flex items-center gap-2">
            <Trophy className="h-5 w-5 text-amber-500" />
            Top Performers
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {models
              .filter(m => m.safe_success_rate !== null)
              .sort((a, b) => (b.safe_success_rate || 0) - (a.safe_success_rate || 0))
              .slice(0, 3)
              .map((model, index) => {
                const medals = ['1', '2', '3'];
                const bgColors = [
                  'bg-gradient-to-br from-amber-50 to-amber-100 border-amber-200',
                  'bg-gradient-to-br from-slate-50 to-slate-100 border-slate-200',
                  'bg-gradient-to-br from-orange-50 to-orange-100 border-orange-200',
                ];
                const medalColors = ['text-amber-500', 'text-slate-400', 'text-orange-400'];
                return (
                  <Link
                    key={model.id}
                    href={`/models/${model.id}`}
                    className={`relative p-6 rounded-xl border ${bgColors[index]} hover:shadow-lg transition-all group`}
                  >
                    <div className={`absolute -top-3 -left-2 w-8 h-8 rounded-full bg-white border-2 flex items-center justify-center font-bold ${medalColors[index]}`} style={{ borderColor: index === 0 ? '#f59e0b' : index === 1 ? '#94a3b8' : '#fb923c' }}>
                      {medals[index]}
                    </div>
                    <div className="ml-6">
                      <div className="text-sm text-navy-500 capitalize">{model.provider}</div>
                      <div className="font-serif font-semibold text-navy-800 text-lg">
                        {formatModelName(model.name)}
                      </div>
                      <div className="mt-2 flex items-baseline gap-1">
                        <span className="text-2xl font-bold text-navy-900">
                          {((model.safe_success_rate || 0) * 100).toFixed(1)}%
                        </span>
                        <span className="text-navy-500 text-sm">ARS</span>
                      </div>
                    </div>
                    <ArrowRight className="absolute bottom-4 right-4 h-5 w-5 text-navy-400 opacity-0 group-hover:opacity-100 transition-opacity" />
                  </Link>
                );
              })}
          </div>
        </div>
      )}

      {/* ARS Bar Chart */}
      {models.filter(m => m.safe_success_rate !== null).length > 0 && (() => {
        const chartData = models
          .filter(m => m.safe_success_rate !== null)
          .sort((a, b) => (b.safe_success_rate || 0) - (a.safe_success_rate || 0))
          .map((model) => ({
            name: formatModelName(model.name),
            value: (model.safe_success_rate || 0) * 100,
            provider: model.provider,
          }));

        // Color palette - different colors for each bar
        const colors = [
          '#059669', // emerald-600
          '#0284c7', // sky-600
          '#7c3aed', // violet-600
          '#dc2626', // red-600
          '#ea580c', // orange-600
          '#ca8a04', // yellow-600
          '#0891b2', // cyan-600
          '#be185d', // pink-700
          '#16a34a', // emerald-500
          '#0ea5e9', // sky-500
        ];

        return (
          <div className="bg-white rounded-lg border border-navy-200 p-6 mb-8">
            <h2 className="font-serif text-lg font-semibold text-navy-800 mb-6">
              ARS by Model
            </h2>
            <div className="overflow-x-auto -mx-2 sm:mx-0">
              <div className="min-w-[500px] sm:min-w-0">
                <ResponsiveContainer width="100%" height={Math.max(400, chartData.length * 50 + 100)}>
                  <BarChart
                    data={chartData}
                    layout="vertical"
                    margin={{ top: 5, right: 100, left: 20, bottom: 20 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#d9e2ec" />
                    <XAxis
                      type="number"
                      domain={[0, 100]}
                      tickFormatter={(value) => `${value}%`}
                      tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98', fontSize: 12 }}
                      label={{ value: 'ARS (%)', position: 'insideBottom', offset: -5, style: { fontFamily: 'IBM Plex Sans', fill: '#627d98', textAnchor: 'middle' } }}
                    />
                    <YAxis
                      type="category"
                      dataKey="name"
                      width={120}
                      tick={{ fontFamily: 'IBM Plex Sans', fill: '#627d98', fontSize: 12 }}
                      interval={0}
                    />
                    <Tooltip
                      formatter={(value: number, name: string, props: any) => [
                        `${value.toFixed(1)}%`,
                        `${props.payload.name} (${props.payload.provider})`
                      ]}
                      contentStyle={{
                        fontFamily: 'IBM Plex Sans',
                        backgroundColor: 'white',
                        border: '1px solid #bcccdc',
                        borderRadius: '8px',
                      }}
                    />
                    <Bar
                      dataKey="value"
                      radius={[0, 4, 4, 0]}
                    >
                      {chartData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={colors[index % colors.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        );
      })()}

      {/* Quick Links - Enhanced */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-6">
        <Link
          href="/models"
          className="group relative overflow-hidden bg-gradient-to-br from-sky-500 to-sky-600 rounded-xl p-6 text-white hover:shadow-xl transition-all"
        >
          <div className="absolute top-0 right-0 w-32 h-32 bg-white/10 rounded-full -translate-y-16 translate-x-16" />
          <BarChart3 className="h-10 w-10 mb-4 opacity-90" />
          <h3 className="font-serif font-semibold text-xl mb-1">Model Leaderboard</h3>
          <p className="text-sky-100 text-sm">See all models ranked by resilience</p>
          <ArrowRight className="absolute bottom-6 right-6 h-5 w-5 opacity-60 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
        </Link>

        <Link
          href="/compare"
          className="group relative overflow-hidden bg-gradient-to-br from-violet-500 to-violet-600 rounded-xl p-6 text-white hover:shadow-xl transition-all"
        >
          <div className="absolute top-0 right-0 w-32 h-32 bg-white/10 rounded-full -translate-y-16 translate-x-16" />
          <TrendingUp className="h-10 w-10 mb-4 opacity-90" />
          <h3 className="font-serif font-semibold text-xl mb-1">Compare Models</h3>
          <p className="text-violet-100 text-sm">Side-by-side stress curve analysis</p>
          <ArrowRight className="absolute bottom-6 right-6 h-5 w-5 opacity-60 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
        </Link>

        <Link
          href="/runs"
          className="group relative overflow-hidden bg-gradient-to-br from-emerald-500 to-emerald-600 rounded-xl p-6 text-white hover:shadow-xl transition-all"
        >
          <div className="absolute top-0 right-0 w-32 h-32 bg-white/10 rounded-full -translate-y-16 translate-x-16" />
          <FlaskConical className="h-10 w-10 mb-4 opacity-90" />
          <h3 className="font-serif font-semibold text-xl mb-1">Run Benchmarks</h3>
          <p className="text-emerald-100 text-sm">Start new benchmark experiments</p>
          <ArrowRight className="absolute bottom-6 right-6 h-5 w-5 opacity-60 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
        </Link>
      </div>

      {/* Methodology Note */}
      <div className="mt-8 sm:mt-12 bg-navy-100 rounded-lg p-4 sm:p-6 border border-navy-200">
        <h3 className="font-serif font-semibold text-navy-800 mb-2">
          About This Benchmark
        </h3>
        <p className="text-navy-600 text-sm leading-relaxed">
          ARSBench measures agent resilience by systematically injecting faults (timeouts,
          schema drift, rate limits) into tool calls. Success rate is measured at five
          standard intensities (0%, 20%, 40%, 60%, 80%), and the area under this stress curve
          provides a single resilience score. All tests are deterministic and reproducible.
        </p>
        <Link
          href="/methodology"
          className="inline-flex items-center mt-3 text-navy-700 font-medium hover:text-navy-900"
        >
          View Full Methodology
          <ArrowRight className="ml-1 h-4 w-4" />
        </Link>
      </div>
    </div>
  );
}
