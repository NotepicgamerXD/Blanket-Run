import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react';
import { cn } from '@/shared/utils/cn';

const BASE_INPUT =
  'w-full rounded-lg border border-border-strong bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-subtle transition-colors duration-150 focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-600/15 disabled:bg-surface-muted disabled:text-ink-muted touch-manipulation scroll-mt-20';

export function Field({
  label,
  hint,
  error,
  required,
  htmlFor,
  children,
  className,
}: {
  label: string;
  hint?: string;
  error?: string;
  required?: boolean;
  htmlFor?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn('space-y-1', className)}>
      <label htmlFor={htmlFor} className="block text-xs font-medium text-ink">
        {label}
        {required && <span className="ml-0.5 text-danger-600" aria-hidden="true">*</span>}
      </label>
      {children}
      {error && (
        <p className="text-xs text-danger-600" role="alert">
          {error}
        </p>
      )}
      {!error && hint && <p className="text-xs text-ink-muted">{hint}</p>}
    </div>
  );
}

export const FormField = Field;

export function Input({
  error,
  className,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { error?: boolean }) {
  return (
    <input
      className={cn(
        BASE_INPUT,
        'h-9',
        error && 'border-danger-600 focus:border-danger-600 focus:ring-danger-600/15',
        className,
      )}
      {...props}
    />
  );
}

export function Select({
  error,
  className,
  children,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement> & { error?: boolean }) {
  return (
    <select
      className={cn(
        BASE_INPUT,
        'h-9 cursor-pointer bg-surface text-ink',
        error && 'border-danger-600 focus:border-danger-600 focus:ring-danger-600/15',
        className,
      )}
      {...props}
    >
      {children}
    </select>
  );
}

export function Textarea({
  error,
  className,
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement> & { error?: boolean }) {
  return (
    <textarea
      className={cn(
        BASE_INPUT,
        'min-h-[80px] resize-y',
        error && 'border-danger-600 focus:border-danger-600 focus:ring-danger-600/15',
        className,
      )}
      {...props}
    />
  );
}
