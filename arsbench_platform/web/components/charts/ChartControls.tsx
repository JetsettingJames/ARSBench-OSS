'use client';

import { useCallback, useRef, useState } from 'react';
import { Download, Maximize2, Minimize2, FileDown } from 'lucide-react';

interface ChartControlsProps {
  chartRef: React.RefObject<HTMLDivElement>;
  chartTitle: string;
  onExportCSV?: () => void;
  csvData?: Array<Record<string, unknown>>;
}

export function ChartControls({
  chartRef,
  chartTitle,
  onExportCSV,
  csvData,
}: ChartControlsProps) {
  const [isFullscreen, setIsFullscreen] = useState(false);

  // Download chart as PNG using SVG serialization
  const downloadPNG = useCallback(async () => {
    if (!chartRef.current) return;

    try {
      // Find SVG element in the chart
      const svg = chartRef.current.querySelector('svg');
      if (!svg) {
        console.warn('No SVG found in chart');
        return;
      }

      // Clone and serialize SVG
      const svgClone = svg.cloneNode(true) as SVGSVGElement;
      const svgData = new XMLSerializer().serializeToString(svgClone);
      const svgBlob = new Blob([svgData], { type: 'image/svg+xml;charset=utf-8' });

      // Create download link for SVG
      const link = document.createElement('a');
      link.download = `${chartTitle.replace(/\s+/g, '-').toLowerCase()}.svg`;
      link.href = URL.createObjectURL(svgBlob);
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (error) {
      console.error('Failed to export chart:', error);
    }
  }, [chartRef, chartTitle]);

  // Download data as CSV
  const downloadCSV = useCallback(() => {
    if (onExportCSV) {
      onExportCSV();
      return;
    }

    if (!csvData || csvData.length === 0) return;

    // Get headers from first row
    const headers = Object.keys(csvData[0]);

    // Build CSV content
    const csvContent = [
      headers.join(','),
      ...csvData.map((row) =>
        headers.map((header) => {
          const value = row[header];
          // Quote strings that contain commas or quotes
          if (typeof value === 'string' && (value.includes(',') || value.includes('"'))) {
            return `"${value.replace(/"/g, '""')}"`;
          }
          return value;
        }).join(',')
      ),
    ].join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `${chartTitle.replace(/\s+/g, '-').toLowerCase()}.csv`;
    link.click();
    URL.revokeObjectURL(link.href);
  }, [csvData, chartTitle, onExportCSV]);

  // Toggle fullscreen
  const toggleFullscreen = useCallback(() => {
    if (!chartRef.current) return;

    if (!isFullscreen) {
      if (chartRef.current.requestFullscreen) {
        chartRef.current.requestFullscreen();
      }
    } else {
      if (document.exitFullscreen) {
        document.exitFullscreen();
      }
    }
    setIsFullscreen(!isFullscreen);
  }, [chartRef, isFullscreen]);

  return (
    <div className="flex items-center gap-1">
      {/* Download PNG */}
      <button
        onClick={downloadPNG}
        className="p-1.5 text-navy-400 hover:text-navy-600 hover:bg-navy-100 rounded transition-colors"
        title="Download as PNG"
      >
        <Download className="h-4 w-4" />
      </button>

      {/* Download CSV */}
      {(csvData || onExportCSV) && (
        <button
          onClick={downloadCSV}
          className="p-1.5 text-navy-400 hover:text-navy-600 hover:bg-navy-100 rounded transition-colors"
          title="Download data as CSV"
        >
          <FileDown className="h-4 w-4" />
        </button>
      )}

      {/* Fullscreen toggle */}
      <button
        onClick={toggleFullscreen}
        className="p-1.5 text-navy-400 hover:text-navy-600 hover:bg-navy-100 rounded transition-colors"
        title={isFullscreen ? 'Exit fullscreen' : 'Fullscreen'}
      >
        {isFullscreen ? (
          <Minimize2 className="h-4 w-4" />
        ) : (
          <Maximize2 className="h-4 w-4" />
        )}
      </button>
    </div>
  );
}

// Utility function to convert chart data to CSV-friendly format
export function prepareCSVData(
  data: Array<Record<string, unknown>>,
  columns?: string[]
): Array<Record<string, unknown>> {
  if (!data || data.length === 0) return [];

  const keys = columns || Object.keys(data[0]);

  return data.map((row) => {
    const csvRow: Record<string, unknown> = {};
    keys.forEach((key) => {
      const value = row[key];
      if (typeof value === 'number') {
        csvRow[key] = Number(value.toFixed(4));
      } else if (Array.isArray(value)) {
        csvRow[key] = value.join(';');
      } else {
        csvRow[key] = value;
      }
    });
    return csvRow;
  });
}
