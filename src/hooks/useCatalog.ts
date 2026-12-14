import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchCatalogData, type LoadedCatalog } from '../data/loadCatalog';
import type { WeeklyChangelog } from '../types/catalog';

export function useCatalog() {
  const [catalog, setCatalog] = useState<LoadedCatalog | null>(null);
  const [changelog, setChangelog] = useState<WeeklyChangelog | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const load = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchCatalogData(controller.signal);
      if (controller.signal.aborted) return;
      setCatalog(data.catalog);
      setChangelog(data.changelog);
    } catch (e) {
      if (controller.signal.aborted) return;
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    load();
    return () => {
      abortRef.current?.abort();
    };
  }, [load]);

  return { catalog, changelog, loading, error, reload: load };
}
