import { useEffect, useRef, type RefObject } from 'react';

export interface UseModalDialogOptions {
  isOpen: boolean;
  containerRef: RefObject<HTMLElement | null>;
  initialFocusRef?: RefObject<HTMLElement | null>;
  onClose: () => void;
}

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'area[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  'summary',
  'iframe',
  '[contenteditable]:not([contenteditable="false"])',
  '[tabindex]:not([tabindex="-1"])',
].join(', ');

function isVisibleFocusable(el: HTMLElement): boolean {
  if (el.closest('[hidden], [inert]')) return false;
  const style = window.getComputedStyle(el);
  if (style.display === 'none' || style.visibility === 'hidden') return false;
  return el.getClientRects().length > 0;
}

function getFocusableElements(container: HTMLElement): HTMLElement[] {
  return Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)).filter(isVisibleFocusable);
}

let activeModalCount = 0;
let savedBodyOverflow = '';
let savedRootInert = false;
let savedRootAriaHidden: string | null = null;
let inertTarget: HTMLElement | null = null;

function lockBackground(container: HTMLElement | null) {
  if (activeModalCount === 0) {
    savedBodyOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const root = document.getElementById('root');
    if (root && (!container || !root.contains(container))) {
      inertTarget = root;
      savedRootInert = root.inert;
      savedRootAriaHidden = root.getAttribute('aria-hidden');
      root.inert = true;
      root.setAttribute('aria-hidden', 'true');
    } else {
      inertTarget = null;
    }
  }
  activeModalCount += 1;
}

function unlockBackground() {
  activeModalCount = Math.max(0, activeModalCount - 1);
  if (activeModalCount === 0) {
    document.body.style.overflow = savedBodyOverflow;

    if (inertTarget) {
      inertTarget.inert = savedRootInert;
      if (savedRootAriaHidden === null) {
        inertTarget.removeAttribute('aria-hidden');
      } else {
        inertTarget.setAttribute('aria-hidden', savedRootAriaHidden);
      }
      inertTarget = null;
    }
  }
}

/**
 * Shared modal dialog accessibility hook:
 * - Isolates the background app shell with `inert` + `aria-hidden="true"` and locks body scroll
 * - Moves initial focus on open and restores previous focus on close
 * - Traps Tab / Shift+Tab within visible focusable elements and closes on Escape
 * - Stores `onClose` in a ref so parent re-renders never reset focus
 */
export function useModalDialog({
  isOpen,
  containerRef,
  initialFocusRef,
  onClose,
}: UseModalDialogOptions): void {
  const onCloseRef = useRef(onClose);
  const containerRefHolder = useRef(containerRef);
  const initialFocusRefHolder = useRef(initialFocusRef);

  onCloseRef.current = onClose;
  containerRefHolder.current = containerRef;
  initialFocusRefHolder.current = initialFocusRef;

  useEffect(() => {
    if (!isOpen) return;

    const prevFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const container = containerRefHolder.current.current;

    lockBackground(container);

    const initialTarget = initialFocusRefHolder.current?.current ?? null;
    if (initialTarget && isVisibleFocusable(initialTarget)) {
      initialTarget.focus();
    } else if (container) {
      const focusables = getFocusableElements(container);
      (focusables[0] ?? container).focus();
    }

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onCloseRef.current();
        return;
      }

      if (e.key !== 'Tab') return;

      const currentContainer = containerRefHolder.current.current;
      if (!currentContainer) return;

      const focusables = getFocusableElements(currentContainer);
      if (focusables.length === 0) {
        e.preventDefault();
        currentContainer.focus();
        return;
      }

      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      const active = document.activeElement instanceof HTMLElement ? document.activeElement : null;

      if (!active || active === currentContainer || !currentContainer.contains(active)) {
        e.preventDefault();
        (e.shiftKey ? last : first).focus();
        return;
      }

      if (e.shiftKey) {
        const beforeFirst =
          active === first ||
          (first.compareDocumentPosition(active) & Node.DOCUMENT_POSITION_PRECEDING) !== 0;
        if (beforeFirst) {
          e.preventDefault();
          last.focus();
        }
      } else {
        const afterLast =
          active === last ||
          (last.compareDocumentPosition(active) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
        if (afterLast) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener('keydown', onKeyDown);

    return () => {
      window.removeEventListener('keydown', onKeyDown);
      unlockBackground();
      if (prevFocus && prevFocus.isConnected) {
        prevFocus.focus();
      }
    };
  }, [isOpen]);
}
