import { useEffect, useId, useRef, type ReactNode } from 'react';
import { X } from 'lucide-react';
import { StatusBadge } from './StatusBadge';
import { formatDateTime, shortUuid } from '@/shared/utils/format';
import type { StatusHistoryEntry } from '@/shared/types/api';

export interface DetailRow {
  label: string;
  value: ReactNode;
}

export function DetailPanel({
  title,
  rows,
  footer,
}: {
  title: string;
  rows: DetailRow[];
  footer?: ReactNode;
}) {
  return (
    <section className="rounded-xl border border-border bg-surface shadow-xs">
      <div className="border-b border-border px-5 py-3.5">
        <h2 className="text-section-heading">{title}</h2>
      </div>
      <dl className="divide-y divide-border px-5">
        {rows.map((row) => (
          <div key={row.label} className="flex items-start justify-between gap-4 py-2.5 text-sm">
            <dt className="text-xs font-medium text-ink-muted shrink-0">{row.label}</dt>
            <dd className="text-right text-ink break-words min-w-0">{row.value}</dd>
          </div>
        ))}
      </dl>
      {footer && <div className="border-t border-border px-5 py-3">{footer}</div>}
    </section>
  );
}

export function Timeline({
  entries,
  emptyText = 'No state transitions recorded yet.',
}: {
  entries: StatusHistoryEntry[];
  emptyText?: string;
}) {
  if (entries.length === 0) {
    return <p className="text-xs text-ink-muted">{emptyText}</p>;
  }

  return (
    <ol className="relative space-y-4 border-l border-border-strong pl-5">
      {entries.map((entry) => (
        <li key={entry.id} className="relative">
          <span
            className="absolute -left-[25px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-surface bg-primary-600"
            aria-hidden="true"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              {entry.from_status && (
                <>
                  <StatusBadge value={entry.from_status} />
                  <span className="text-xs text-ink-muted" aria-hidden="true">
                    →
                  </span>
                </>
              )}
              <StatusBadge value={entry.to_status} />
            </div>
            <time className="font-mono text-[11px] tabular-nums text-ink-muted">
              {formatDateTime(entry.created_at)}
            </time>
          </div>
          {(entry.reason || entry.actor_id) && (
            <p className="mt-1 text-xs text-ink-muted">
              {entry.reason ? <span>{entry.reason}</span> : null}
              {entry.reason && entry.actor_id ? ' · ' : ''}
              {entry.actor_id ? (
                <span className="font-mono">Actor {shortUuid(entry.actor_id)}</span>
              ) : null}
            </p>
          )}
        </li>
      ))}
    </ol>
  );
}

export function ResponsiveDrawer({
  open,
  title,
  description,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  description?: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const titleId = useId();
  const descId = useId();
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const prevFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const panel = panelRef.current;
    if (panel && !panel.contains(document.activeElement)) {
      panel.focus();
    }
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      prevFocus?.focus?.();
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-navy-950/45 overscroll-contain backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      aria-describedby={description ? descId : undefined}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        className="flex h-full w-full max-w-lg flex-col border-l border-border bg-surface shadow-xl focus:outline-none"
      >
        <div className="flex items-start justify-between gap-3 border-b border-border px-5 py-4">
          <div className="min-w-0">
            <h2 id={titleId} className="text-base font-semibold text-ink">
              {title}
            </h2>
            {description && (
              <p id={descId} className="mt-0.5 text-xs text-ink-muted">
                {description}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-ink-muted hover:bg-surface-muted hover:text-ink transition-colors cursor-pointer touch-manipulation"
            aria-label="Close drawer"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto overscroll-contain p-5">{children}</div>
      </div>
    </div>
  );
}
