import { useId, type ReactNode } from 'react';

interface FilterGroupProps {
  label: string;
  children: ReactNode;
  className?: string;
  footer?: ReactNode;
}

export function FilterGroup({ label, children, className = 'space-y-1', footer }: FilterGroupProps) {
  const headingId = useId();

  return (
    <div>
      <h3 id={headingId} className="mb-1.5 px-2.5 text-[12px] font-medium" style={{ color: 'var(--text-muted)' }}>
        {label}
      </h3>
      <div role="group" aria-labelledby={headingId} className={className}>
        {children}
      </div>
      {footer}
    </div>
  );
}
