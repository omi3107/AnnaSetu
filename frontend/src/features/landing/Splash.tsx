import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { WinterHero } from '../../design';
import { useAuth } from '../accounts-roles';
import './landing.css';

const MIN_MS = 800;
const MAX_MS = 2_500;

/** Calm branded first second while sign-in state loads. */
export function Splash() {
  const { t } = useTranslation();
  const { status } = useAuth();
  const [minDone, setMinDone] = useState(false);
  const [gone, setGone] = useState(false);
  const leaving = minDone && status !== 'loading';

  useEffect(() => {
    const min = setTimeout(() => setMinDone(true), MIN_MS);
    const max = setTimeout(() => setGone(true), MAX_MS);
    return () => {
      clearTimeout(min);
      clearTimeout(max);
    };
  }, []);
  useEffect(() => {
    if (!leaving) return;
    const id = setTimeout(() => setGone(true), 500);
    return () => clearTimeout(id);
  }, [leaving]);

  if (gone) return null;
  return (
    <div className={leaving ? 'splash splash--leaving' : 'splash'}>
      <WinterHero className="splash__hero">
        <div className="splash__brand">
          <img src="/icons/icon.svg" alt="" width="96" height="96" />
          <p className="splash__name">{t('app.name')}</p>
          <p>{t('app.tagline')}</p>
        </div>
      </WinterHero>
    </div>
  );
}
