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

/** 1 … 4 5 [6] 7 8 … 1223: first, last, and a window around the current page. */
export function pageWindow(page: number, totalPages: number, radius = 2): (number | 'gap')[] {
  const pages = new Set<number>([1, totalPages]);
  for (let p = page - radius; p <= page + radius; p++) {
    if (p >= 1 && p <= totalPages) pages.add(p);
  }
  const sorted = [...pages].sort((a, b) => a - b);
  const out: (number | 'gap')[] = [];
  for (let i = 0; i < sorted.length; i++) {
    if (i > 0 && sorted[i] - sorted[i - 1] > 1) {
      // A single hidden page is shown instead of an ellipsis
      if (sorted[i] - sorted[i - 1] === 2) out.push(sorted[i] - 1);
      else out.push('gap');
    }
    out.push(sorted[i]);
  }
  return out;
}

export function Pagination({ page, pageSize, totalItems, lang, onPageChange, onPageSizeChange }: PaginationProps) {
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
  if (totalItems === 0) return null;
  const items = pageWindow(page, totalPages);

  const navBtn =
    'press inline-flex h-8 items-center gap-1 px-3 rounded-full border text-[13px] font-medium cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed hover:bg-[var(--accent-primary-soft)]';

  return (
    <nav
      aria-label={t(lang, 'paginationLabel')}
      className="mt-6 flex flex-wrap items-center justify-between gap-3 text-[13px]"
    >
      <div className="flex items-center gap-1" style={{ color: 'var(--text-muted)' }}>
        <span className="mr-1">{t(lang, 'perPage')}</span>
        {[30, 60, 100].map((sz) => (
          <button
            key={sz}
            type="button"
            aria-pressed={pageSize === sz}
            aria-label={`${t(lang, 'perPage')} ${sz}`}
            onClick={() => onPageSizeChange(sz)}
            className="press h-8 min-w-8 px-2.5 rounded-full font-mono-num cursor-pointer"
            style={{
              backgroundColor: pageSize === sz ? 'var(--accent-primary-soft)' : 'transparent',
              color: pageSize === sz ? 'var(--text-primary)' : 'var(--text-muted)',
              fontWeight: pageSize === sz ? 600 : 400,
            }}
          >
            {sz}
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-1">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          aria-label={t(lang, 'pagePrev')}
          className={navBtn}
          style={{ borderColor: 'var(--border-control)', color: 'var(--text-primary)', backgroundColor: 'var(--bg-surface)' }}
        >
          <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
          <span className="hidden sm:inline">{t(lang, 'pagePrev')}</span>
        </button>

        {items.map((it, idx) =>
          it === 'gap' ? (
            <span key={`gap-${idx}`} className="px-1 font-mono-num" style={{ color: 'var(--text-muted)' }} aria-hidden="true">
              …
            </span>
          ) : (
            <button
              key={it}
              type="button"
              onClick={() => onPageChange(it)}
              aria-label={t(lang, 'pageLabel', { n: it })}
              aria-current={it === page ? 'page' : undefined}
              className="press h-8 min-w-8 px-2 rounded-full font-mono-num text-[12px] cursor-pointer"
              style={{
                backgroundColor: it === page ? 'var(--accent-primary)' : 'transparent',
                color: it === page ? 'var(--accent-primary-fg)' : 'var(--text-secondary)',
                fontWeight: it === page ? 600 : 400,
              }}
            >
              {it.toLocaleString()}
            </button>
          )
        )}

        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          aria-label={t(lang, 'pageNext')}
          className={navBtn}
          style={{ borderColor: 'var(--border-control)', color: 'var(--text-primary)', backgroundColor: 'var(--bg-surface)' }}
        >
          <span className="hidden sm:inline">{t(lang, 'pageNext')}</span>
          <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
        </button>
      </div>
    </nav>
  );
}
