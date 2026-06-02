import clsx from 'clsx';
import type { RunStatus } from '@/lib/api';

interface StatusBadgeProps {
  status: RunStatus;
}

const statusConfig = {
  pending: { label: 'Pending', className: 'status-pending' },
  running: { label: 'Running', className: 'status-running' },
  completed: { label: 'Completed', className: 'status-completed' },
  failed: { label: 'Failed', className: 'status-failed' },
  cancelled: { label: 'Cancelled', className: 'status-cancelled' },
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const config = statusConfig[status] || statusConfig.pending;
  
  return (
    <span className={clsx('status-badge', config.className)}>
      {config.label}
    </span>
  );
}
