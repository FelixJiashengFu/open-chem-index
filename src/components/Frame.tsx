/** Faint vertical rails that frame the page column. */
export function Rails() {
  return <div aria-hidden="true" className="rails" />;
}

/** A full-bleed hairline; a rivet sits where it meets each rail. */
export function Divider({ className = '' }: { className?: string }) {
  return (
    <div aria-hidden="true" className={`divider ${className}`}>
      <div className="divider-col">
        <span className="rivet l" />
        <span className="rivet r" />
      </div>
    </div>
  );
}

/** The page column every section shares, so rails, header and content line up. */
export function Column({ className = '', children }: { className?: string; children: React.ReactNode }) {
  return <div className={`relative mx-auto w-full max-w-[1360px] px-4 sm:px-8 ${className}`}>{children}</div>;
}
