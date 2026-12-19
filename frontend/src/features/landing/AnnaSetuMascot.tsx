/**
 * Original AnnaSetu winter mascot: a warm steaming food container wearing a knitted winter cap (D57).
 * Built as pure vector/pixel-grid SVG with zero external assets.
 */
export function AnnaSetuMascot({ className = '' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 128 128"
      width="128"
      height="128"
      className={className}
      role="img"
      aria-label="AnnaSetu Mascot: warm food container in a winter cap"
    >
      {/* Gentle steam wisps */}
      <g fill="#F8FCFF" opacity="0.85">
        <rect x="44" y="14" width="4" height="8" rx="2" />
        <rect x="48" y="8" width="4" height="8" rx="2" />
        <rect x="64" y="10" width="4" height="10" rx="2" />
        <rect x="60" y="4" width="4" height="8" rx="2" />
        <rect x="80" y="14" width="4" height="8" rx="2" />
      </g>

      {/* Woolly winter cap pom-pom */}
      <circle cx="64" cy="24" r="7" fill="#FAF7F0" stroke="#D8D0C2" strokeWidth="2" />

      {/* Winter cap dome (deep forest green + amber stripe) */}
      <path d="M36 48 C36 28, 92 28, 92 48 Z" fill="#1B4332" stroke="#0C261A" strokeWidth="2.5" />
      <rect x="37" y="41" width="54" height="6" rx="2" fill="#D97706" />

      {/* Knitted cap brim */}
      <rect x="32" y="46" width="64" height="10" rx="5" fill="#FAF7F0" stroke="#1E2723" strokeWidth="2.5" />
      <line x1="44" y1="47" x2="44" y2="55" stroke="#D8D0C2" strokeWidth="2" />
      <line x1="57" y1="47" x2="57" y2="55" stroke="#D8D0C2" strokeWidth="2" />
      <line x1="71" y1="47" x2="71" y2="55" stroke="#D8D0C2" strokeWidth="2" />
      <line x1="84" y1="47" x2="84" y2="55" stroke="#D8D0C2" strokeWidth="2" />

      {/* Food container / handi handles */}
      <rect x="20" y="68" width="12" height="10" rx="4" fill="#D97706" stroke="#1E2723" strokeWidth="2.5" />
      <rect x="96" y="68" width="12" height="10" rx="4" fill="#D97706" stroke="#1E2723" strokeWidth="2.5" />

      {/* Steaming food container body */}
      <rect x="28" y="56" width="72" height="52" rx="14" fill="#E89E38" stroke="#1E2723" strokeWidth="3" />
      <rect x="28" y="56" width="72" height="12" rx="6" fill="#F6B95E" stroke="#1E2723" strokeWidth="2.5" />

      {/* Warm sage leaf emblem & friendly face */}
      <circle cx="50" cy="82" r="3.5" fill="#1E2723" />
      <circle cx="78" cy="82" r="3.5" fill="#1E2723" />
      <circle cx="49" cy="81" r="1.2" fill="#FFFFFF" />
      <circle cx="77" cy="81" r="1.2" fill="#FFFFFF" />
      <path d="M56 90 Q64 96 72 90" fill="none" stroke="#1E2723" strokeWidth="3" strokeLinecap="round" />

      {/* Rosy cheeks */}
      <circle cx="42" cy="87" r="3.5" fill="#D97706" opacity="0.65" />
      <circle cx="86" cy="87" r="3.5" fill="#D97706" opacity="0.65" />

      {/* Snow ground base under container */}
      <rect x="22" y="108" width="84" height="8" rx="4" fill="#F8FCFF" />
    </svg>
  );
}
