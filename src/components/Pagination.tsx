import { ChevronLeft, ChevronRight } from 'lucide-react';
import { t } from '../i18n/translations';
import type { Lang } from '../types/catalog';

interface PaginationProps {
  page: number;
  pageSize: number;
  totalItems: number;
  lang: Lang;
  onPageChange: (page: number) => void;
  onPageSizeChange: (size: number) => void;
}

export function Pagination({
  page,
  pageSize,
  totalItems,
  lang,
  onPageChange,
  onPageSizeChange,
}: PaginationProps) {
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
  if (totalItems === 0) return null;

  return (
    <nav
      aria-label={t(lang, 'paginationLabel')}
      className="mt-4 px-3.5 sm:px-4 py-3 rounded-xl border flex flex-wrap items-center justify-between gap-3 text-xs"
      style={{
        backgroundColor: 'var(--bg-surface)',
        borderColor: 'var(--border-default)',
      }}
    >
      <div className="flex items-center gap-2" style={{ color: 'var(--text-muted)' }}>
        <span>{t(lang, 'perPage')}:</span>
        {[30, 60, 100].map((sz) => (
          <button
            key={sz}
            type="button"
            aria-pressed={pageSize === sz}
            aria-label={`${t(lang, 'perPage')} ${sz}`}
            onClick={() => onPageSizeChange(sz)}
            className="px-2 py-1 rounded font-mono-num cursor-pointer"
            style={{
              backgroundColor: pageSize === sz ? 'var(--accent-primary-soft)' : 'transparent',
              color: pageSize === sz ? 'var(--accent-primary)' : 'var(--text-secondary)',
              fontWeight: pageSize === sz ? 600 : 400,
            }}
          >
            {sz}
          </button>
        ))}
      </div>

      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          aria-label={t(lang, 'pagePrev')}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
          style={{ borderColor: 'var(--border-default)', color: 'var(--text-primary)' }}
        >
          <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
          <span>{t(lang, 'pagePrev')}</span>
        </button>

        <span className="font-mono-num px-2" aria-current="page" style={{ color: 'var(--text-secondary)' }}>
          {page} / {totalPages}
        </span>

        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          aria-label={t(lang, 'pageNext')}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
          style={{ borderColor: 'var(--border-default)', color: 'var(--text-primary)' }}
        >
          <span>{t(lang, 'pageNext')}</span>
          <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
        </button>
      </div>
    </nav>
  );
}
