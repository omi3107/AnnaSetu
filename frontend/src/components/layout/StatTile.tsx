import type { ReactNode } from 'react';
import { Card } from '../ui';
import '../ui/ui.css';

export function StatTile({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: string | number;
  hint?: string;
  icon?: ReactNode;
}) {
  return (
    <Card>
      <div className="as-stat-tile">
        <span className="as-stat-tile__label">
          {icon}
          <span>{label}</span>
        </span>
        <span className="as-stat-tile__value">{value}</span>
        {hint && <span className="as-stat-tile__hint">{hint}</span>}
      </div>
    </Card>
  );
}
