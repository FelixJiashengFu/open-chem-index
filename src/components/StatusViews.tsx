import { AlertTriangle, FlaskConical, RotateCcw } from 'lucide-react';
import { t } from '../i18n/translations';
import type { Lang } from '../types/catalog';

export function LoadingView({ lang }: { lang: Lang }) {
  return (
    <div className="max-w-[1440px] mx-auto px-3 sm:px-6 py-12 space-y-6" aria-busy="true">
      <div className="text-center space-y-2">
        <FlaskConical className="w-8 h-8 mx-auto animate-pulse" style={{ color: 'var(--accent-primary)' }} aria-hidden="true" />
        <h2 className="text-base font-semibold">{t(lang, 'loadingTitle')}</h2>
        <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
          {t(lang, 'loadingDesc')}
        </p>
      </div>
      <div className="space-y-3 max-w-4xl mx-auto">
        {Array.from({ length: 6 }).map((_, i) => (
          <div
            key={i}
            className="h-20 rounded-xl border animate-pulse"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
          />
        ))}
      </div>
    </div>
  );
}

export function ErrorView({ lang, message, onRetry }: { lang: Lang; message: string; onRetry: () => void }) {
  return (
    <div
      role="alert"
      className="max-w-lg mx-auto my-16 p-6 rounded-xl border text-center space-y-3"
      style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
    >
      <AlertTriangle className="w-8 h-8 mx-auto" style={{ color: 'var(--accent-amber)' }} aria-hidden="true" />
      <h2 className="text-base font-semibold">{t(lang, 'errorTitle')}</h2>
      <p className="text-xs font-mono-num break-words" style={{ color: 'var(--text-muted)' }}>
        {message}
      </p>
      <button
        type="button"
        onClick={onRetry}
        className="px-4 py-2 rounded-lg text-xs font-semibold cursor-pointer transition-opacity hover:opacity-90"
        style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--accent-primary-fg)' }}
      >
        {t(lang, 'retry')}
      </button>
    </div>
  );
}

export function EmptyView({ lang, onReset }: { lang: Lang; onReset: () => void }) {
  return (
    <div
      role="status"
      className="p-8 sm:p-10 rounded-xl border text-center space-y-3"
      style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
    >
      <FlaskConical className="w-8 h-8 mx-auto" style={{ color: 'var(--text-muted)' }} aria-hidden="true" />
      <h3 className="text-sm font-semibold">{t(lang, 'emptyTitle')}</h3>
      <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
        {t(lang, 'emptyDesc')}
      </p>
      <button
        type="button"
        onClick={onReset}
        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold cursor-pointer transition-opacity hover:opacity-90"
        style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--accent-primary-fg)' }}
      >
        <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
        <span>{t(lang, 'resetFilters')}</span>
      </button>
    </div>
  );
}
