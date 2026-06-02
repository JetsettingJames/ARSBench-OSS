import { Info } from 'lucide-react';
import clsx from 'clsx';

interface MetricCardProps {
  label: string;
  value: string | number;
  subtitle?: string;
  trend?: 'up' | 'down' | 'neutral';
  trendValue?: string;
  methodologyType?: string;
  className?: string;
}

export function MetricCard({
  label,
  value,
  subtitle,
  trend,
  trendValue,
  methodologyType,
  className,
}: MetricCardProps) {
  return (
    <div className={clsx('metric-card', className)}>
      <div className="flex items-start justify-between">
        <div>
          <p className="metric-card-label">{label}</p>
          <p className="metric-card-value">{value}</p>
          {subtitle && (
            <p className="text-sm text-navy-500 mt-1">{subtitle}</p>
          )}
        </div>
        
        <div className="flex items-center space-x-2">
          {trend && trendValue && (
            <span
              className={clsx(
                'text-sm font-medium',
                trend === 'up' && 'text-emerald-600',
                trend === 'down' && 'text-rose-600',
                trend === 'neutral' && 'text-navy-500'
              )}
            >
              {trend === 'up' && '↑'}
              {trend === 'down' && '↓'}
              {trendValue}
            </span>
          )}
          
          {methodologyType && (
            <a
              href={`/methodology#${methodologyType}`}
              className="text-navy-400 hover:text-navy-600 transition-colors"
              title="View methodology"
            >
              <Info className="h-4 w-4" />
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
