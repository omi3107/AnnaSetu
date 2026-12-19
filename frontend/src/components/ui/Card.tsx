import type { ReactNode } from 'react';
import './ui.css';

export interface CardProps {
  children: ReactNode;
  interactive?: boolean;
  className?: string;
}

export function Card({ children, interactive = false, className = '' }: CardProps) {
  return (
    <section className={['as-card', interactive ? 'as-card--interactive' : '', className].filter(Boolean).join(' ')}>
      {children}
    </section>
  );
}

export function CardHeader({ title, action }: { title: ReactNode; action?: ReactNode }) {
  return (
    <div className="as-card__header">
      <h2 className="as-card__title">{title}</h2>
      {action}
    </div>
  );
}
