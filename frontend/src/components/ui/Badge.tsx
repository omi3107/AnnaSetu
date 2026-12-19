import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from 'lucide-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import type { VerdictLevel } from '../../types';
import './ui.css';

export function StatusBadge({
  tone = 'neutral',
  icon,
  children,
}: {
  tone?: 'safe' | 'caution' | 'unsafe' | 'neutral' | 'primary';
  icon?: ReactNode;
  children: ReactNode;
}) {
  return (
    <span className={`as-badge as-badge--${tone}`}>
      {icon}
      <span>{children}</span>
    </span>
  );
}

/** Colour-blind-safe Verdict badge: always pairs colour with icon and text label (D52). */
export function VerdictBadge({ verdict, expired }: { verdict: VerdictLevel; expired?: boolean }) {
  const { t } = useTranslation();
  if (expired) {
    return (
      <StatusBadge tone="unsafe" icon={<ShieldAlert size={14} aria-hidden="true" />}>
        {t('safety.verdicts.EXPIRED')}
      </StatusBadge>
    );
  }
  if (verdict === 'SAFE') {
    return (
      <StatusBadge tone="safe" icon={<CheckCircle2 size={14} aria-hidden="true" />}>
        {t('safety.verdicts.SAFE')}
      </StatusBadge>
    );
  }
  if (verdict === 'CAUTION') {
    return (
      <StatusBadge tone="caution" icon={<AlertTriangle size={14} aria-hidden="true" />}>
        {t('safety.verdicts.CAUTION')}
      </StatusBadge>
    );
  }
  return (
    <StatusBadge tone="unsafe" icon={<ShieldAlert size={14} aria-hidden="true" />}>
      {t('safety.verdicts.UNSAFE')}
    </StatusBadge>
  );
}

export function InfoChip({ children }: { children: ReactNode }) {
  return (
    <StatusBadge tone="primary" icon={<Info size={13} aria-hidden="true" />}>
      {children}
    </StatusBadge>
  );
}
