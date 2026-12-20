/** Order-style status steps: done ✓, current ●, next ○ (design.md §5). */
export function Timeline({ steps, current, label }: { steps: string[]; current: number; label: string }) {
  return (
    <ol className="timeline" aria-label={label}>
      {steps.map((step, i) => (
        <li key={step} className={i < current ? 'is-done' : i === current ? 'is-current' : ''} aria-current={i === current ? 'step' : undefined}>
          <span className="timeline__dot" aria-hidden="true">{i < current ? '✓' : ''}</span>
          <span>{step}</span>
        </li>
      ))}
    </ol>
  );
}
