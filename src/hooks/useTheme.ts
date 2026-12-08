import { useEffect, useState } from 'react';

function systemPrefersDark(): boolean {
  try {
    return window.matchMedia('(prefers-color-scheme: dark)').matches;
  } catch {
    return false;
  }
}

function readSaved(): 'dark' | 'light' | null {
  try {
    const saved = localStorage.getItem('oci_theme');
    return saved === 'dark' || saved === 'light' ? saved : null;
  } catch {
    return null;
  }
}

/** Theme follows the system until the visitor picks one with the toggle; the pick is remembered. */
export function useTheme() {
  const [explicit, setExplicit] = useState<'dark' | 'light' | null>(() => readSaved());
  const [systemDark, setSystemDark] = useState<boolean>(() => systemPrefersDark());
  const dark = explicit ? explicit === 'dark' : systemDark;

  useEffect(() => {
    let mq: MediaQueryList | null = null;
    try {
      mq = window.matchMedia('(prefers-color-scheme: dark)');
    } catch {
      return;
    }
    const onChange = (e: MediaQueryListEvent) => setSystemDark(e.matches);
    mq.addEventListener('change', onChange);
    return () => mq?.removeEventListener('change', onChange);
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  const toggleTheme = () => {
    const next = dark ? 'light' : 'dark';
    setExplicit(next);
    try {
      localStorage.setItem('oci_theme', next);
    } catch {
      // ignore storage errors
    }
  };

  return { dark, toggleTheme };
}
