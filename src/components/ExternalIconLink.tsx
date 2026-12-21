import { ArrowUpRight } from 'lucide-react';

interface ExternalIconLinkProps {
  href: string;
  label: string;
  title?: string;
  className?: string;
}

export function ExternalIconLink({ href, label, title, className }: ExternalIconLinkProps) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={label}
      title={title}
      className={`inline-flex min-h-6 min-w-6 items-center justify-center p-1 rounded hover:opacity-75 shrink-0${className ? ` ${className}` : ''}`}
      style={{ color: 'var(--text-muted)' }}
    >
      <ArrowUpRight className="w-3.5 h-3.5" aria-hidden="true" />
    </a>
  );
}
