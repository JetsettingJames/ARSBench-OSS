'use client';

import { useState, useEffect } from 'react';
import { Info, X } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { getMethodology, type Methodology } from '@/lib/api';

interface MethodologyTooltipProps {
  graphType: string;
  className?: string;
}

export function MethodologyTooltip({ graphType, className }: MethodologyTooltipProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [methodology, setMethodology] = useState<Methodology | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (isOpen && !methodology) {
      setLoading(true);
      getMethodology(graphType)
        .then(setMethodology)
        .catch(console.error)
        .finally(() => setLoading(false));
    }
  }, [isOpen, graphType, methodology]);

  return (
    <div className={`relative inline-block ${className}`}>
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="text-navy-400 hover:text-navy-600 transition-colors p-1"
        title="View methodology"
      >
        <Info className="h-4 w-4" />
      </button>

      {isOpen && (
        <>
          {/* Backdrop */}
          <div
            className="fixed inset-0 z-40"
            onClick={() => setIsOpen(false)}
          />

          {/* Tooltip */}
          <div className="methodology-tooltip z-50 w-96 max-h-96 overflow-auto">
            <div className="flex items-start justify-between mb-3">
              <h3 className="font-serif font-semibold text-navy-800">
                {methodology?.title || 'Methodology'}
              </h3>
              <button
                onClick={() => setIsOpen(false)}
                className="text-navy-400 hover:text-navy-600"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {loading ? (
              <div className="text-navy-500 text-sm">Loading...</div>
            ) : methodology ? (
              <div className="prose prose-sm prose-navy">
                <ReactMarkdown>{methodology.description_md}</ReactMarkdown>
              </div>
            ) : (
              <div className="text-navy-500 text-sm">
                Methodology not available
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
