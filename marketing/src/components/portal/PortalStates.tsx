import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  RefreshCw,
  SearchX,
  WifiOff,
} from 'lucide-react';
import type { ReactNode } from 'react';

export function OfflineStatusPill({
  lastSyncedLabel,
}: {
  lastSyncedLabel?: string | null;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="inline-flex items-center gap-2 rounded-full border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-900"
    >
      <WifiOff className="h-3.5 w-3.5 shrink-0 text-amber-700" aria-hidden="true" />
      <span>Offline</span>
      {lastSyncedLabel && (
        <span className="font-normal text-amber-800">
          · Cached ({lastSyncedLabel})
        </span>
      )}
    </div>
  );
}

export function SlowNetworkBanner({
  steps,
  activeIndex,
  timedOut,
  onRetry,
  onKeepWaiting,
}: {
  steps: string[];
  activeIndex: number;
  timedOut: boolean;
  onRetry?: () => void;
  onKeepWaiting?: () => void;
}) {
  return (
    <div
      role="status"
      className="rounded-brand-md border border-amber-200 bg-amber-50/90 p-3.5 text-sm text-amber-900"
    >
      <div className="flex items-start gap-2.5">
        <Clock className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className="font-semibold">
            {timedOut
              ? 'Still confirming with the server (slow connection).'
              : 'Connection is slower than usual — please keep this screen open.'}
          </p>
          <p className="mt-0.5 text-xs text-amber-800">
            No duplicate booking or double charge will be created.
          </p>
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5 text-xs font-medium">
            {steps.map((step, idx) => (
              <span key={step} className="inline-flex items-center gap-1.5">
                <span
                  className={`rounded-full px-2.5 py-0.5 ${
                    idx <= activeIndex
                      ? 'bg-brand-forest text-white'
                      : 'bg-amber-100 text-amber-800'
                  }`}
                >
                  {step}
                </span>
                {idx < steps.length - 1 && (
                  <span className="text-amber-500" aria-hidden="true">→</span>
                )}
              </span>
            ))}
          </div>
          {timedOut && (onRetry || onKeepWaiting) && (
            <div className="mt-3 flex flex-wrap gap-2">
              {onRetry && (
                <button
                  type="button"
                  onClick={onRetry}
                  className="btn-tactile inline-flex min-h-[40px] items-center gap-1.5 rounded-brand-sm bg-brand-forest px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-brand-brunswick"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Retry
                </button>
              )}
              {onKeepWaiting && (
                <button
                  type="button"
                  onClick={onKeepWaiting}
                  className="btn-tactile inline-flex min-h-[40px] items-center rounded-brand-sm border border-amber-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                >
                  Keep Waiting
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export function PortalErrorAlert({
  title,
  reason,
  safetyNote,
  primaryLabel = 'Retry',
  onPrimary,
  secondaryLabel,
  onSecondary,
}: {
  title: string;
  reason: string;
  safetyNote: string;
  primaryLabel?: string;
  onPrimary?: () => void;
  secondaryLabel?: string;
  onSecondary?: () => void;
}) {
  return (
    <div
      role="alert"
      className="rounded-brand-lg border border-red-200 bg-red-50/80 p-5 text-left"
    >
      <div className="flex items-start gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-red-100 text-action-danger">
          <AlertTriangle className="h-4.5 w-4.5" aria-hidden="true" />
        </div>
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold text-brand-obsidian">{title}</h3>
          <p className="mt-1 text-sm text-red-900">{reason}</p>
          <p className="mt-1 text-xs font-medium text-emerald-800">{safetyNote}</p>
          {(onPrimary || onSecondary) && (
            <div className="mt-4 flex flex-wrap gap-2.5">
              {onPrimary && (
                <button
                  type="button"
                  onClick={onPrimary}
                  className="btn-tactile inline-flex min-h-[44px] items-center gap-1.5 rounded-brand-md bg-brand-forest px-4 py-2 text-sm font-semibold text-white hover:bg-brand-brunswick"
                >
                  <RefreshCw className="h-4 w-4" aria-hidden="true" />
                  {primaryLabel}
                </button>
              )}
              {secondaryLabel && onSecondary && (
                <button
                  type="button"
                  onClick={onSecondary}
                  className="btn-tactile inline-flex min-h-[44px] items-center rounded-brand-md border border-surface-border bg-white px-4 py-2 text-sm font-semibold text-brand-obsidian hover:bg-surface-cardMuted"
                >
                  {secondaryLabel}
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export function PortalEmptyCard({
  icon,
  title,
  description,
  ctaLabel,
  onCta,
}: {
  icon: ReactNode;
  title: string;
  description: string;
  ctaLabel: string;
  onCta: () => void;
}) {
  return (
    <div className="rounded-brand-xl border border-surface-border bg-white px-6 py-12 text-center shadow-apple-sm">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-brand-frost text-brand-forest">
        {icon}
      </div>
      <h3 className="mt-4 text-lg font-semibold text-brand-obsidian">{title}</h3>
      <p className="mx-auto mt-1.5 max-w-md text-sm text-slate-600">{description}</p>
      <button
        type="button"
        onClick={onCta}
        className="btn-tactile mt-6 inline-flex min-h-[44px] items-center justify-center rounded-brand-md bg-brand-forest px-5 py-2.5 text-sm font-semibold text-white shadow-apple-sm hover:bg-brand-brunswick"
      >
        {ctaLabel}
      </button>
    </div>
  );
}

export function PortalNoResultsCard({
  criteriaSummary,
  suggestion,
  primaryLabel = 'Clear Filters',
  onPrimary,
  secondaryLabel,
  onSecondary,
}: {
  criteriaSummary: string;
  suggestion: string;
  primaryLabel?: string;
  onPrimary: () => void;
  secondaryLabel?: string;
  onSecondary?: () => void;
}) {
  return (
    <div className="rounded-brand-xl border border-surface-border bg-white px-6 py-12 text-center shadow-apple-sm">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-surface-cardMuted text-slate-600">
        <SearchX className="h-6 w-6" aria-hidden="true" />
      </div>
      <h3 className="mt-4 text-lg font-semibold text-brand-obsidian">{criteriaSummary}</h3>
      <p className="mx-auto mt-1.5 max-w-md text-sm text-slate-600">{suggestion}</p>
      <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
        <button
          type="button"
          onClick={onPrimary}
          className="btn-tactile inline-flex min-h-[44px] items-center justify-center rounded-brand-md bg-brand-forest px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-brunswick"
        >
          {primaryLabel}
        </button>
        {secondaryLabel && onSecondary && (
          <button
            type="button"
            onClick={onSecondary}
            className="btn-tactile inline-flex min-h-[44px] items-center justify-center rounded-brand-md border border-surface-border bg-white px-5 py-2.5 text-sm font-semibold text-brand-obsidian hover:bg-surface-cardMuted"
          >
            {secondaryLabel}
          </button>
        )}
      </div>
    </div>
  );
}

export function FieldValidationHint({
  error,
  validText,
  helperText,
}: {
  error?: string | null;
  validText?: string | null;
  helperText?: string;
}) {
  if (error) {
    return (
      <p className="mt-1.5 flex items-center gap-1.5 text-xs font-medium text-action-danger">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{error}</span>
      </p>
    );
  }
  if (validText) {
    return (
      <p className="mt-1.5 flex items-center gap-1.5 text-xs font-medium text-brand-forest">
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{validText}</span>
      </p>
    );
  }
  if (helperText) {
    return <p className="mt-1.5 text-xs text-slate-500">{helperText}</p>;
  }
  return null;
}

export function VenueCardSkeletonGrid() {
  return (
    <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true">
      {Array.from({ length: 6 }).map((_, idx) => (
        <div
          key={idx}
          className="overflow-hidden rounded-brand-xl border border-surface-border bg-white shadow-apple-sm"
        >
          <div className="h-44 animate-pulse bg-slate-200/80" />
          <div className="space-y-3 p-5">
            <div className="h-5 w-3/4 animate-pulse rounded bg-slate-200/80" />
            <div className="h-4 w-1/2 animate-pulse rounded bg-slate-100" />
            <div className="flex gap-2 pt-1">
              <div className="h-6 w-14 animate-pulse rounded-full bg-slate-100" />
              <div className="h-6 w-20 animate-pulse rounded-full bg-slate-100" />
            </div>
            <div className="flex items-center justify-between border-t border-slate-100 pt-3">
              <div className="h-6 w-24 animate-pulse rounded bg-slate-200/70" />
              <div className="h-10 w-28 animate-pulse rounded-brand-md bg-slate-200/80" />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

export function SlotGridSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true">
      {['Morning', 'Afternoon', 'Evening Floodlight'].map((label) => (
        <div key={label} className="space-y-3">
          <div className="h-4 w-40 animate-pulse rounded bg-slate-200/80" />
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <div
                key={i}
                className="h-[78px] animate-pulse rounded-brand-md border border-surface-border bg-white"
              />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
