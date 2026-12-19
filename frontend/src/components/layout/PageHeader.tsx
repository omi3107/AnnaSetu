import type { ReactNode } from 'react';
import '../ui/ui.css';

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="as-page-header">
      <div>
        <h1>{title}</h1>
        {subtitle && <p className="as-page-header__subtitle">{subtitle}</p>}
      </div>
      {actions && <div style={{ display: 'flex', gap: 'var(--as-space-sm)', flexWrap: 'wrap' }}>{actions}</div>}
    </div>
  );
}
