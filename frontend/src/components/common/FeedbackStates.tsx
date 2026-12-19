import { AlertCircle, Inbox, RefreshCw, WifiOff } from 'lucide-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { APP_CONFIG } from '../../config/constants';
import { ApiError } from '../../lib/api/errors';
import { Button, StatusBadge } from '../ui';
import '../ui/ui.css';

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="as-empty">
      <Inbox size={28} aria-hidden="true" />
      <h3>{title}</h3>
      {description && <p className="as-page-header__subtitle">{description}</p>}
      {action}
    </div>
  );
}

export function LoadingState({ count = 3 }: { count?: number }) {
  return (
    <div className="as-grid" aria-busy="true">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="as-skeleton" />
      ))}
    </div>
  );
}

export function toFriendlyErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

export function ErrorBanner({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry?: () => void;
}) {
  const { t } = useTranslation();
  if (!error) return null;
  const message = toFriendlyErrorMessage(error, t('common.genericError'));
  return (
    <div className="as-banner as-banner--error" role="alert">
      <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
        <AlertCircle size={18} aria-hidden="true" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <Button variant="outline" onClick={onRetry}>
          <RefreshCw size={15} aria-hidden="true" />
          {t('common.retry')}
        </Button>
      )}
    </div>
  );
}

export function OfflineBanner() {
  const { t } = useTranslation();
  return (
    <div className="as-banner as-banner--caution" role="status">
      <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
        <WifiOff size={18} aria-hidden="true" />
        <span>{t('common.offlineNotice')}</span>
      </div>
    </div>
  );
}

export function MockModeBadge() {
  const { t } = useTranslation();
  if (!APP_CONFIG.useMockApi) return null;
  return <StatusBadge tone="caution">{t('common.demoMockMode')}</StatusBadge>;
}
