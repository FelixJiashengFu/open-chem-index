import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

export type AnnouncementPoliteness = 'polite' | 'assertive';

interface LiveAnnouncerContextValue {
  announce: (message: string, politeness?: AnnouncementPoliteness) => void;
}

const LiveAnnouncerContext = createContext<LiveAnnouncerContextValue>({
  announce: () => {},
});

export function LiveAnnouncerProvider({ children }: { children: ReactNode }) {
  const [politeMessage, setPoliteMessage] = useState('');
  const [assertiveMessage, setAssertiveMessage] = useState('');
  const politeRafRef = useRef<number | null>(null);
  const assertiveRafRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (politeRafRef.current !== null) {
        cancelAnimationFrame(politeRafRef.current);
      }
      if (assertiveRafRef.current !== null) {
        cancelAnimationFrame(assertiveRafRef.current);
      }
    };
  }, []);

  const announce = useCallback((message: string, politeness: AnnouncementPoliteness = 'polite') => {
    const trimmed = message.trim();
    const rafRef = politeness === 'assertive' ? assertiveRafRef : politeRafRef;
    const setMessage = politeness === 'assertive' ? setAssertiveMessage : setPoliteMessage;

    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }

    // Clear first so consecutive identical announcements still trigger screen reader output.
    setMessage('');

    if (!trimmed) return;

    rafRef.current = requestAnimationFrame(() => {
      rafRef.current = null;
      setMessage(trimmed);
    });
  }, []);

  const value = useMemo(() => ({ announce }), [announce]);

  const regions = (
    <>
      <div className="sr-only" role="status" aria-live="polite" aria-atomic="true">
        {politeMessage}
      </div>
      <div className="sr-only" role="alert" aria-live="assertive" aria-atomic="true">
        {assertiveMessage}
      </div>
    </>
  );

  // An open dialog makes #root inert and aria-hidden (useModalDialog). The live regions live beside the
  // dialog in <body>, so "copied" and "copy failed" from inside the drawer still reach screen readers.
  return (
    <LiveAnnouncerContext.Provider value={value}>
      {children}
      {typeof document === 'undefined' ? regions : createPortal(regions, document.body)}
    </LiveAnnouncerContext.Provider>
  );
}

export function useLiveAnnouncer(): LiveAnnouncerContextValue {
  return useContext(LiveAnnouncerContext);
}
