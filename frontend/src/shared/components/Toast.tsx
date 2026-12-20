import { createContext, useCallback, useContext, useState, type ReactNode } from 'react';
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';
import { cn } from '@/shared/utils/cn';

export type ToastVariant = 'success' | 'error' | 'warning' | 'info';

export interface ToastItem {
  id: string;
  variant: ToastVariant;
  title: string;
  message?: string;
}

interface ToastContextValue {
  push: (variant: ToastVariant, title: string, message?: string) => void;
  success: (title: string, message?: string) => void;
  error: (title: string, message?: string) => void;
  warning: (title: string, message?: string) => void;
  info: (title: string, message?: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const remove = useCallback((id: string) => {
    setItems((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const push = useCallback(
    (variant: ToastVariant, title: string, message?: string) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setItems((prev) => [...prev, { id, variant, title, message }]);
      window.setTimeout(() => remove(id), 5000);
    },
    [remove],
  );

  const value: ToastContextValue = {
    push,
    success: (title, message) => push('success', title, message),
    error: (title, message) => push('error', title, message),
    warning: (title, message) => push('warning', title, message),
    info: (title, message) => push('info', title, message),
  };

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        className="fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2 pointer-events-none"
        aria-live="polite"
      >
        {items.map((item) => {
          const styles = {
            success: 'border-success-600/25 bg-white text-ink',
            error: 'border-danger-600/30 bg-white text-ink',
            warning: 'border-warning-600/30 bg-white text-ink',
            info: 'border-primary-600/30 bg-white text-ink',
          }[item.variant];

          const Icon = {
            success: CheckCircle2,
            error: AlertCircle,
            warning: AlertTriangle,
            info: Info,
          }[item.variant];

          const iconColor = {
            success: 'text-success-600',
            error: 'text-danger-600',
            warning: 'text-warning-600',
            info: 'text-primary-700',
          }[item.variant];

          return (
            <div
              key={item.id}
              role="alert"
              className={cn(
                'pointer-events-auto flex items-start gap-3 rounded-lg border p-3.5 shadow-lg transition-[opacity,transform] duration-150',
                styles,
              )}
            >
              <Icon className={cn('h-4 w-4 mt-0.5 shrink-0', iconColor)} aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium leading-5">{item.title}</p>
                {item.message && (
                  <p className="mt-0.5 text-xs text-ink-muted leading-4">{item.message}</p>
                )}
              </div>
              <button
                type="button"
                onClick={() => remove(item.id)}
                className="rounded p-0.5 text-ink-muted hover:bg-surface-muted hover:text-ink transition-colors cursor-pointer"
                aria-label="Dismiss notification"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error('useToast must be used within ToastProvider');
  }
  return ctx;
}
