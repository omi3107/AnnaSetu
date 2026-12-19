import { useTranslation } from 'react-i18next';
import type { Tiles } from './impactApi';

/** Big number tiles, each with a one-line "what this means" (D51, D52, D73). */
export function ImpactTiles({ tiles }: { tiles: Tiles }) {
  const { t, i18n } = useTranslation();
  const n = new Intl.NumberFormat(i18n.resolvedLanguage === 'hi' ? 'hi-IN' : 'en-IN');
  const items = [
    { key: 'meals', value: n.format(tiles.mealsServed), label: t('impact.tiles.meals'), means: t('impact.tiles.mealsMeans') },
    {
      key: 'kg',
      value: n.format(tiles.estimatedKg),
      label: t('impact.tiles.kg'),
      means: t('impact.tiles.kgMeans'),
      badge: t('impact.estimate'),
    },
    {
      key: 'safe',
      value: tiles.pctWithinSafeTime === null ? '—' : `${n.format(tiles.pctWithinSafeTime)}%`,
      label: t('impact.tiles.safe'),
      means: t('impact.tiles.safeMeans'),
    },
  ];
  return (
    <ul className="im-tiles">
      {items.map((it) => (
        <li key={it.key} className="im-tile" aria-label={it.label}>
          <span className="im-tile__value">{it.value}</span>
          <span className="im-tile__label">
            {it.label}
            {it.badge && <span className="im-badge">{it.badge}</span>}
          </span>
          <span className="im-means">{it.means}</span>
        </li>
      ))}
    </ul>
  );
}
