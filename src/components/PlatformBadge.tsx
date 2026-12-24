import { Globe } from 'lucide-react';
import type { Lang } from '../types/catalog';

const PLATFORM_STYLES: Record<string, { bg: string; text: string }> = {
  gitlab: { bg: 'var(--plat-gitlab-bg)', text: 'var(--plat-gitlab-text)' },
  huggingface: { bg: 'var(--plat-hf-bg)', text: 'var(--plat-hf-text)' },
  zenodo: { bg: 'var(--plat-zenodo-bg)', text: 'var(--plat-zenodo-text)' },
  'cran-bioc': { bg: 'var(--plat-cran-bg)', text: 'var(--plat-cran-text)' },
  'conda-pypi': { bg: 'var(--plat-conda-bg)', text: 'var(--plat-conda-text)' },
  'biotools-rsd': { bg: 'var(--plat-dir-bg)', text: 'var(--plat-dir-text)' },
  'spectro-dir': { bg: 'var(--plat-dir-bg)', text: 'var(--plat-dir-text)' },
  journals: { bg: 'var(--plat-journal-bg)', text: 'var(--plat-journal-text)' },
  sourceforge: { bg: 'var(--plat-other-bg)', text: 'var(--plat-other-text)' },
  'julia-matlab': { bg: 'var(--plat-other-bg)', text: 'var(--plat-other-text)' },
  maven: { bg: 'var(--plat-other-bg)', text: 'var(--plat-other-text)' },
  'academic-web': { bg: 'var(--plat-other-bg)', text: 'var(--plat-other-text)' },
};

interface PlatformBadgeProps {
  platformId: string;
  nameZh: string;
  nameEn: string;
  lang: Lang;
  onClick?: () => void;
}

export function PlatformBadge({ platformId, nameZh, nameEn, lang, onClick }: PlatformBadgeProps) {
  if (platformId === 'github') return null;
  const style = PLATFORM_STYLES[platformId] || PLATFORM_STYLES['academic-web'];
  const label = lang === 'zh' ? nameZh || nameEn || platformId : nameEn || nameZh || platformId;

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        className="press inline-flex items-center justify-center gap-1 min-h-6 min-w-6 px-2 py-1 rounded-full text-[10.5px] font-semibold cursor-pointer max-w-full truncate"
        style={{ backgroundColor: style.bg, color: style.text }}
      >
        <Globe className="w-2.5 h-2.5 shrink-0" aria-hidden="true" />
        <span className="truncate">{label}</span>
      </button>
    );
  }

  return (
    <span
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-semibold max-w-full truncate"
      style={{ backgroundColor: style.bg, color: style.text }}
    >
      <Globe className="w-2.5 h-2.5 shrink-0" aria-hidden="true" />
      <span className="truncate">{label}</span>
    </span>
  );
}
