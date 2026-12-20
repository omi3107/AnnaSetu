import { type ReactNode, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { startSnow } from './snow';
import './winter.css';

const KEY = 'as.winterFx';
const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches ?? false;

function stored(): boolean {
  try {
    const v = localStorage.getItem(KEY);
    if (v) return v === 'on';
  } catch {
    // Storage blocked.
  }
  return !reducedMotion();
}

/** Winter sky with snow and mist. Hero screens only (D57): splash, landing, sign-in. */
export function WinterHero({ children, actions, className = '' }: { children: ReactNode; actions?: ReactNode; className?: string }) {
  const { t } = useTranslation();
  const canvas = useRef<HTMLCanvasElement>(null);
  const [on, setOn] = useState(stored);

  useEffect(() => {
    if (!on || !canvas.current) return;
    return startSnow(canvas.current, !reducedMotion());
  }, [on]);

  function toggle() {
    setOn(!on);
    try {
      localStorage.setItem(KEY, on ? 'off' : 'on');
    } catch {
      // Not remembered.
    }
  }

  return (
    <div className={`winter ${className}`}>
      <div className="winter__fx" aria-hidden="true">
        {on && <canvas ref={canvas} className="winter__snow" />}
        {on && <div className="winter__mist" />}
      </div>
      <div className="winter__bar">
        {actions}
        <button type="button" className="winter__toggle" aria-pressed={on} onClick={toggle} title={t(on ? 'winter.on' : 'winter.off')}>
          <span aria-hidden="true">❄</span>
          <span className="visually-hidden">{t('winter.label')}</span>
        </button>
      </div>
      <div className="winter__content">{children}</div>
    </div>
  );
}
