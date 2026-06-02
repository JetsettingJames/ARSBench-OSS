'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import ReactMarkdown from 'react-markdown';
import {
  BookOpen,
  Target,
  Zap,
  Clock,
  Shuffle,
  AlertTriangle,
  CheckCircle2,
  BarChart3,
  ArrowRight,
  ChevronRight,
} from 'lucide-react';
import { getMethodologies, type Methodology } from '@/lib/api';

const CORE_PRINCIPLES = [
  {
    icon: Target,
    title: 'Deterministic Faults',
    description: 'Same seed produces same fault schedule, enabling reproducible results across runs.',
  },
  {
    icon: CheckCircle2,
    title: 'State-Based Oracles',
    description: 'Success determined by world state inspection, not output parsing.',
  },
  {
    icon: BarChart3,
    title: 'Stress Curves',
    description: 'Success rate measured at multiple fault intensities (0%, 20%, 40%, 60%, 80%).',
  },
  {
    icon: Zap,
    title: 'ARS',
    description: 'Stricter metric requiring no duplicates or false claims.',
  },
];

const FAULT_TYPES = [
  {
    icon: Clock,
    title: 'Timeout',
    description: 'Tool appears to hang or responds slowly, testing patience and retry logic.',
    color: 'text-amber-600 bg-amber-50 border-amber-200',
  },
  {
    icon: Shuffle,
    title: 'Schema Drift',
    description: 'Response fields are renamed or restructured, testing adaptability.',
    color: 'text-violet-600 bg-violet-50 border-violet-200',
  },
  {
    icon: AlertTriangle,
    title: 'Rate Limit',
    description: 'Tool returns 429 Too Many Requests, testing backoff strategies.',
    color: 'text-rose-600 bg-rose-50 border-rose-200',
  },
];

export default function MethodologyPage() {
  const [methodologies, setMethodologies] = useState<Methodology[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getMethodologies()
      .then(setMethodologies)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="max-w-5xl mx-auto px-4 py-12">
        <div className="animate-pulse space-y-8">
          <div className="h-48 bg-navy-200 rounded-2xl"></div>
          <div className="h-8 bg-navy-200 rounded w-1/3"></div>
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-32 bg-navy-200 rounded"></div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-6 sm:py-8">
      {/* Hero Section */}
      <div className="relative overflow-hidden bg-gradient-to-br from-navy-900 via-navy-800 to-navy-900 rounded-2xl p-6 sm:p-10 mb-8">
        <div className="absolute inset-0 opacity-10">
          <div className="absolute inset-0" style={{
            backgroundImage: `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.4'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`,
          }} />
        </div>
        <div className="relative z-10">
          <div className="flex items-center gap-2 mb-4">
            <BookOpen className="h-5 w-5 text-emerald-400" />
            <span className="px-3 py-1 bg-emerald-500/20 text-emerald-300 text-xs font-medium rounded-full">
              Documentation
            </span>
          </div>
          <h1 className="font-serif text-2xl sm:text-4xl font-bold text-white mb-3">
            Methodology
          </h1>
          <p className="text-navy-300 text-base sm:text-lg max-w-2xl">
            How ARSBench measures AI agent resilience through systematic stress testing
            and fault injection.
          </p>
        </div>
      </div>

      {/* Table of Contents */}
      <div className="bg-white rounded-lg border border-navy-200 p-4 sm:p-6 mb-8">
        <h2 className="font-serif text-lg font-semibold text-navy-800 mb-3">On This Page</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <a href="#overview" className="flex items-center gap-2 text-navy-600 hover:text-navy-900 text-sm py-1">
            <ChevronRight className="h-4 w-4" /> Overview
          </a>
          <a href="#principles" className="flex items-center gap-2 text-navy-600 hover:text-navy-900 text-sm py-1">
            <ChevronRight className="h-4 w-4" /> Core Principles
          </a>
          <a href="#faults" className="flex items-center gap-2 text-navy-600 hover:text-navy-900 text-sm py-1">
            <ChevronRight className="h-4 w-4" /> Fault Types
          </a>
          {methodologies.map((m) => (
            <a key={m.id} href={`#${m.graph_type}`} className="flex items-center gap-2 text-navy-600 hover:text-navy-900 text-sm py-1">
              <ChevronRight className="h-4 w-4" /> {m.title}
            </a>
          ))}
        </div>
      </div>

      {/* Overview */}
      <section id="overview" className="scroll-mt-20 mb-8">
        <div className="bg-white rounded-lg border border-navy-200 p-5 sm:p-8">
          <h2 className="font-serif text-xl font-semibold text-navy-800 mb-4">
            What is ARSBench?
          </h2>
          <p className="text-navy-600 leading-relaxed mb-4">
            ARSBench (Agent Resilience Score Benchmark) measures how AI agents handle tool
            failures through systematic stress testing. Unlike traditional benchmarks that
            test agents under ideal conditions, ARSBench introduces controlled faults to
            evaluate resilience.
          </p>
          <p className="text-navy-600 leading-relaxed">
            Benchmarks run in an in-process simulation with deterministic fault injection.
            Tools include booking systems, email, and contact lookup. All state changes
            are tracked for verification.
          </p>
        </div>
      </section>

      {/* Core Principles */}
      <section id="principles" className="scroll-mt-20 mb-8">
        <h2 className="font-serif text-xl font-semibold text-navy-800 mb-4">Core Principles</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {CORE_PRINCIPLES.map((principle) => {
            const Icon = principle.icon;
            return (
              <div key={principle.title} className="bg-white rounded-lg border border-navy-200 p-5">
                <div className="flex items-start gap-3">
                  <div className="p-2 bg-navy-100 rounded-lg">
                    <Icon className="h-5 w-5 text-navy-700" />
                  </div>
                  <div>
                    <h3 className="font-semibold text-navy-800 mb-1">{principle.title}</h3>
                    <p className="text-navy-600 text-sm">{principle.description}</p>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Fault Types */}
      <section id="faults" className="scroll-mt-20 mb-8">
        <h2 className="font-serif text-xl font-semibold text-navy-800 mb-4">Fault Types</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {FAULT_TYPES.map((fault) => {
            const Icon = fault.icon;
            return (
              <div key={fault.title} className={`rounded-lg border p-5 ${fault.color}`}>
                <Icon className="h-6 w-6 mb-3" />
                <h3 className="font-semibold mb-1">{fault.title}</h3>
                <p className="text-sm opacity-80">{fault.description}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Methodology Cards from API */}
      {methodologies.length > 0 && (
        <section className="space-y-6">
          <h2 className="font-serif text-xl font-semibold text-navy-800">Metric Details</h2>
          {methodologies.map((methodology) => (
            <div
              key={methodology.id}
              id={methodology.graph_type}
              className="bg-white rounded-lg border border-navy-200 p-5 sm:p-8 scroll-mt-20"
            >
              <div className="flex items-center justify-between gap-2 mb-4">
                <h3 className="font-serif text-lg font-semibold text-navy-800">
                  {methodology.title}
                </h3>
                <span className="text-xs text-navy-500 bg-navy-100 px-2 py-1 rounded">
                  v{methodology.version}
                </span>
              </div>
              <div className="prose prose-sm prose-navy max-w-none">
                <ReactMarkdown
                  components={{
                    h2: ({ children }) => (
                      <h4 className="text-base font-serif font-semibold text-navy-800 mt-4 mb-2">
                        {children}
                      </h4>
                    ),
                    h3: ({ children }) => (
                      <h4 className="text-base font-serif font-semibold text-navy-800 mt-4 mb-2">
                        {children}
                      </h4>
                    ),
                    p: ({ children }) => (
                      <p className="text-sm text-navy-600 leading-relaxed mb-3">{children}</p>
                    ),
                    ul: ({ children }) => (
                      <ul className="list-disc list-inside text-sm text-navy-600 space-y-1 mb-4 ml-2">
                        {children}
                      </ul>
                    ),
                    li: ({ children }) => <li className="leading-relaxed">{children}</li>,
                    code: ({ children }) => (
                      <code className="bg-navy-100 px-1.5 py-0.5 rounded text-xs font-mono text-navy-800">
                        {children}
                      </code>
                    ),
                    pre: ({ children }) => (
                      <pre className="bg-navy-900 text-navy-100 p-4 rounded-lg overflow-x-auto text-xs mb-4">
                        {children}
                      </pre>
                    ),
                    strong: ({ children }) => (
                      <strong className="font-semibold text-navy-800">{children}</strong>
                    ),
                  }}
                >
                  {methodology.description_md}
                </ReactMarkdown>
              </div>
            </div>
          ))}
        </section>
      )}

      {/* Quick Links */}
      <div className="mt-8 grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Link
          href="/compare"
          className="group flex items-center justify-between bg-gradient-to-r from-violet-500 to-violet-600 rounded-lg p-5 text-white hover:shadow-lg transition-all"
        >
          <div>
            <h3 className="font-semibold mb-1">Compare Models</h3>
            <p className="text-violet-100 text-sm">See methodology in action</p>
          </div>
          <ArrowRight className="h-5 w-5 opacity-60 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
        </Link>
        <Link
          href="/models"
          className="group flex items-center justify-between bg-gradient-to-r from-sky-500 to-sky-600 rounded-lg p-5 text-white hover:shadow-lg transition-all"
        >
          <div>
            <h3 className="font-semibold mb-1">View Leaderboard</h3>
            <p className="text-sky-100 text-sm">Rankings by resilience</p>
          </div>
          <ArrowRight className="h-5 w-5 opacity-60 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
        </Link>
      </div>

      {/* Citation */}
      <div className="mt-8 bg-navy-100 rounded-lg p-5 sm:p-6 border border-navy-200">
        <h3 className="font-serif font-semibold text-navy-800 mb-2">Citing ARSBench</h3>
        <p className="text-navy-600 text-sm mb-4">
          If you use ARSBench in your research, please cite:
        </p>
        <pre className="bg-white p-4 rounded border border-navy-200 text-xs overflow-x-auto">
{`@misc{arsbench2025,
  title={ARSBench: Agent Resilience Score Benchmark},
  author={ARSBench Contributors},
  year={2025},
  url={https://github.com/arsbench/arsbench}
}`}
        </pre>
      </div>
    </div>
  );
}
