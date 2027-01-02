import { useEffect } from 'react';
import { AlertTriangle, FlaskConical, RotateCcw } from 'lucide-react';
import { t } from '../i18n/translations';
import type { Lang } from '../types/catalog';
import { useLiveAnnouncer } from './LiveAnnouncer';

export function LoadingView({
  lang,
  announceOnMount = false,
  inline = false,
}: {
  lang: Lang;
  announceOnMount?: boolean;
  inline?: boolean;
}) {
  const { announce } = useLiveAnnouncer();

  useEffect(() => {
    if (announceOnMount) {
      announce(t(lang, 'loadingTitle'), 'polite');
    }
  }, [announceOnMount, announce, lang]);

  return (
    <div
      role="status"
      aria-busy="true"
      className="relative max-w-[1360px] mx-auto px-4 sm:px-8 py-12 space-y-6"
    >
      <div className="text-center space-y-2">
        <FlaskConical className="w-8 h-8 mx-auto animate-pulse" style={{ color: 'var(--accent-primary)' }} aria-hidden="true" />
        {inline ? (
          <h2 className="text-base font-semibold">{t(lang, 'loadingTitle')}</h2>
        ) : (
          <h1 className="text-base font-semibold">{t(lang, 'loadingTitle')}</h1>
        )}
        <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
          {t(lang, 'loadingDesc')}
        </p>
      </div>
      <div className="space-y-3 max-w-4xl mx-auto">
        {Array.from({ length: 6 }).map((_, i) => (
          <div
            key={i}
            className="h-24 rounded-2xl border animate-pulse"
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
      className="relative max-w-lg mx-auto my-16 p-8 rounded-3xl border text-center space-y-3"
      style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
    >
      <AlertTriangle className="w-8 h-8 mx-auto" style={{ color: 'var(--accent-amber)' }} aria-hidden="true" />
      <h1 className="text-base font-semibold">{t(lang, 'errorTitle')}</h1>
      <p className="text-xs font-mono-num break-words" style={{ color: 'var(--text-muted)' }}>
        {message}
      </p>
      <button
        type="button"
        onClick={onRetry}
        className="press px-5 h-10 rounded-full text-[13px] font-semibold cursor-pointer hover:opacity-90"
        style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--accent-primary-fg)' }}
      >
        {t(lang, 'retry')}
      </button>
    </div>
  );
}

export function HydratingListView({ lang }: { lang: Lang }) {
  return (
    <div
      role="status"
      aria-busy="true"
      className="space-y-4"
    >
      <div
        className="p-6 sm:p-8 rounded-3xl border text-center space-y-2"
        style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
      >
        <FlaskConical className="w-7 h-7 mx-auto animate-pulse" style={{ color: 'var(--accent-primary)' }} aria-hidden="true" />
        <h3 className="text-sm font-semibold">{t(lang, 'hydratingFullTitle')}</h3>
        <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
          {t(lang, 'hydratingFullDesc')}
        </p>
      </div>
      <div className="space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <div
            key={i}
            className="h-24 rounded-2xl border animate-pulse"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-default)' }}
          />
        ))}
      </div>
    </div>
  );
}

export function EmptyView({ lang, onReset }: { lang: Lang; onReset: () => void }) {
  return (
    <div
      role="status"
      className="p-10 sm:p-14 rounded-3xl border text-center space-y-3"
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
        className="press inline-flex items-center gap-1.5 px-4 h-10 rounded-full text-[13px] font-semibold cursor-pointer hover:opacity-90"
        style={{ backgroundColor: 'var(--accent-primary)', color: 'var(--accent-primary-fg)' }}
      >
        <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
        <span>{t(lang, 'resetFilters')}</span>
      </button>
    </div>
  );
}
