/**
 * Reusable UI primitives, kept in one file so the wizard screens read like
 * documents: rules instead of boxes, figures in the serif, labels in mono.
 */

import { clsx } from "clsx";
import { useId, type ReactNode } from "react";

export function ProgressBar({
  value,
  max = 100,
  label,
  tone = "navy",
  className,
}: {
  value: number;
  max?: number;
  label?: string;
  tone?: "navy" | "accent" | "amber" | "red";
  className?: string;
}) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  // The accent marks what needs a look (a low score); a healthy bar stays in ink.
  const fill = tone === "red" || tone === "amber" ? "bg-accent-500" : "bg-navy-900";
  return (
    <div className={clsx("w-full", className)}>
      {label && (
        <div className="mb-2 flex items-baseline justify-between gap-4 text-xs text-navy-600">
          <span>{label}</span>
          <span className="font-mono text-navy-900">{pct.toFixed(0)}</span>
        </div>
      )}
      <div className="relative h-[2px] w-full bg-navy-200">
        <div className={clsx("absolute inset-y-0 left-0 transition-[width] duration-700", fill)} style={{ width: `${pct}%` }} />
        <div
          className={clsx("absolute top-1/2 h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full", fill)}
          style={{ left: `${pct}%` }}
        />
      </div>
    </div>
  );
}

const two = (n: number) => String(n).padStart(2, "0");

export function StepHeader({
  step,
  total,
  title,
  subtitle,
}: {
  step: number;
  total: number;
  title: string;
  subtitle?: string;
}) {
  return (
    <header className="mb-10">
      <p className="eyebrow mb-4">
        paso {two(step)} / {two(total)}
      </p>
      <h1 className="section-title">{title}</h1>
      {subtitle && <p className="section-subtitle">{subtitle}</p>}
    </header>
  );
}

export function WizardFooter({
  onBack,
  onNext,
  nextLabel = "Siguiente",
  backLabel = "Atrás",
  nextDisabled = false,
}: {
  onBack?: () => void;
  onNext?: () => void;
  nextLabel?: string;
  backLabel?: string;
  nextDisabled?: boolean;
}) {
  return (
    <div className="mt-12 flex items-center justify-between border-t border-navy-200 pt-6">
      <div>
        {onBack && (
          <button type="button" onClick={onBack} className="btn-ghost before:content-['←']">
            {backLabel}
          </button>
        )}
      </div>
      <div>
        {onNext && (
          <button type="button" onClick={onNext} className="btn-primary" disabled={nextDisabled}>
            {nextLabel} <span aria-hidden="true">→</span>
          </button>
        )}
      </div>
    </div>
  );
}

/** A section of a step: a rule, a title and its content, without a box around it. */
export function Card({
  title,
  subtitle,
  children,
  className,
  action,
}: {
  title?: string;
  subtitle?: string;
  children: ReactNode;
  className?: string;
  action?: ReactNode;
}) {
  return (
    <section className={clsx("border-t border-navy-200 pb-4 pt-5", className)}>
      {(title || action) && (
        <header className="mb-5 flex items-start justify-between gap-4">
          <div>
            {title && <h2 className="text-xl font-medium tracking-[-0.01em] text-navy-900">{title}</h2>}
            {subtitle && <p className="mt-1.5 max-w-2xl text-sm text-navy-600">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function FieldError({ message }: { message?: string }) {
  if (!message) return null;
  return <p className="mt-1 text-xs text-red-600">{message}</p>;
}

/** A readout: a small label in mono, the figure in the serif with digits that line up. */
export function StatTile({
  label,
  value,
  hint,
  tone = "navy",
}: {
  label: string;
  value: string | number;
  hint?: string;
  tone?: "navy" | "accent";
}) {
  return (
    <div className="glass lift rounded-lg p-4">
      <div className="font-mono text-xs text-navy-500">{label}</div>
      <div
        className={clsx(
          "mt-1.5 text-2xl font-medium tracking-[-0.01em] [font-variant-numeric:tabular-nums]",
          tone === "accent" ? "text-accent-600" : "text-navy-900",
        )}
      >
        {value}
      </div>
      {hint && <div className="mt-1 text-xs leading-snug text-navy-500">{hint}</div>}
    </div>
  );
}

export function NumberField({
  label,
  value,
  onChange,
  min,
  max,
  step = 1,
  hint,
  suffix,
  error,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  min?: number;
  max?: number;
  step?: number;
  hint?: string;
  suffix?: string;
  error?: string;
}) {
  const id = useId();
  return (
    <div>
      <label className="label" htmlFor={id}>{label}</label>
      <div className="relative">
        <input
          id={id}
          type="number"
          value={Number.isFinite(value) ? value : 0}
          min={min}
          max={max}
          step={step}
          onChange={(e) => {
            const v = parseFloat(e.target.value);
            onChange(Number.isNaN(v) ? 0 : v);
          }}
          className={clsx("input pr-12", error && "border-red-500")}
        />
        {suffix && (
          <span className="absolute inset-y-0 right-3 flex items-center text-xs text-navy-400 pointer-events-none">
            {suffix}
          </span>
        )}
      </div>
      {hint && <p className="mt-1 text-xs text-navy-500">{hint}</p>}
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}

export function TextField({
  label,
  value,
  onChange,
  onBlur,
  placeholder,
  hint,
  error,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  onBlur?: () => void;
  placeholder?: string;
  hint?: string;
  error?: string;
}) {
  const id = useId();
  return (
    <div>
      <label className="label" htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onBlur={onBlur}
        placeholder={placeholder}
        className={clsx("input", error && "border-red-500")}
      />
      {hint && <p className="mt-1 text-xs text-navy-500">{hint}</p>}
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}

export function TextAreaField({
  label,
  value,
  onChange,
  onBlur,
  placeholder,
  rows = 3,
  hint,
  error,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  onBlur?: () => void;
  placeholder?: string;
  rows?: number;
  hint?: string;
  error?: string;
}) {
  const id = useId();
  return (
    <div>
      <label className="label" htmlFor={id}>{label}</label>
      <textarea
        id={id}
        value={value}
        rows={rows}
        onChange={(e) => onChange(e.target.value)}
        onBlur={onBlur}
        placeholder={placeholder}
        className={clsx("textarea", error && "border-red-500")}
      />
      {hint && <p className="mt-1 text-xs text-navy-500">{hint}</p>}
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}
