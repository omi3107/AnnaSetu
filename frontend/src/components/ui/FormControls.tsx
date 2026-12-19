import { Minus, Plus } from 'lucide-react';
import { type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes, useId } from 'react';
import { Button } from './Button';
import './ui.css';

interface BaseFieldProps {
  label: string;
  hint?: string;
  error?: string;
}

export function InputField({
  label,
  hint,
  error,
  className = '',
  id,
  ...rest
}: BaseFieldProps & InputHTMLAttributes<HTMLInputElement>) {
  const autoId = useId();
  const fieldId = id ?? autoId;
  return (
    <div className="as-field">
      <label className="as-field__label" htmlFor={fieldId}>
        {label}
      </label>
      <input
        id={fieldId}
        className={['as-input', error ? 'as-input--error' : '', className].filter(Boolean).join(' ')}
        aria-invalid={Boolean(error) || undefined}
        {...rest}
      />
      {hint && !error && <span className="as-field__hint">{hint}</span>}
      {error && (
        <span className="as-field__error" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

export function SelectField({
  label,
  hint,
  error,
  children,
  className = '',
  id,
  ...rest
}: BaseFieldProps & SelectHTMLAttributes<HTMLSelectElement> & { children: ReactNode }) {
  const autoId = useId();
  const fieldId = id ?? autoId;
  return (
    <div className="as-field">
      <label className="as-field__label" htmlFor={fieldId}>
        {label}
      </label>
      <select
        id={fieldId}
        className={['as-select', error ? 'as-input--error' : '', className].filter(Boolean).join(' ')}
        aria-invalid={Boolean(error) || undefined}
        {...rest}
      >
        {children}
      </select>
      {hint && !error && <span className="as-field__hint">{hint}</span>}
      {error && (
        <span className="as-field__error" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

export function TextareaField({
  label,
  hint,
  error,
  className = '',
  id,
  ...rest
}: BaseFieldProps & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const autoId = useId();
  const fieldId = id ?? autoId;
  return (
    <div className="as-field">
      <label className="as-field__label" htmlFor={fieldId}>
        {label}
      </label>
      <textarea
        id={fieldId}
        className={['as-textarea', error ? 'as-input--error' : '', className].filter(Boolean).join(' ')}
        aria-invalid={Boolean(error) || undefined}
        {...rest}
      />
      {hint && !error && <span className="as-field__hint">{hint}</span>}
      {error && (
        <span className="as-field__error" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

export function NumberStepper({
  value,
  min = 0,
  max = 10000,
  step = 1,
  onChange,
  decrementLabel,
  incrementLabel,
}: {
  value: number;
  min?: number;
  max?: number;
  step?: number;
  onChange: (next: number) => void;
  decrementLabel: string;
  incrementLabel: string;
}) {
  return (
    <div className="as-stepper">
      <Button
        variant="outline"
        aria-label={decrementLabel}
        disabled={value <= min}
        onClick={() => onChange(Math.max(min, value - step))}
      >
        <Minus size={18} aria-hidden="true" />
      </Button>
      <span className="as-stepper__value" aria-live="polite">
        {value}
      </span>
      <Button
        variant="outline"
        aria-label={incrementLabel}
        disabled={value >= max}
        onClick={() => onChange(Math.min(max, value + step))}
      >
        <Plus size={18} aria-hidden="true" />
      </Button>
    </div>
  );
}

export function Chip({
  active,
  onClick,
  children,
}: {
  active?: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      className={['as-chip', active ? 'as-chip--active' : ''].filter(Boolean).join(' ')}
      aria-pressed={Boolean(active)}
      onClick={onClick}
    >
      {children}
    </button>
  );
}
