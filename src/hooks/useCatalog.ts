import { useCallback, useEffect, useRef, useState } from 'react';
import {
  fetchFullCatalogData,
  fetchInitialCatalogData,
  type LoadedCatalog,
} from '../data/loadCatalog';
import type { WeeklyChangelog } from '../types/catalog';

export function useCatalog() {
  const [catalog, setCatalog] = useState<LoadedCatalog | null>(null);
  const [changelog, setChangelog] = useState<WeeklyChangelog | null>(null);
  const [loading, setLoading] = useState(true);
  const [isHydratingFull, setIsHydratingFull] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const load = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setIsHydratingFull(false);
    setError(null);
    try {
      const initial = await fetchInitialCatalogData(controller.signal);
      if (controller.signal.aborted) return;
      setCatalog(initial.catalog);
      setChangelog(initial.changelog);
      setLoading(false);

      if (initial.isPartial) {
        setIsHydratingFull(true);
        try {
          const fullCatalog = await fetchFullCatalogData(
            initial.catalog.meta,
            initial.catalog.descZhMap,
            controller.signal,
          );
          if (controller.signal.aborted) return;
          setCatalog(fullCatalog);
        } catch (e) {
          if (controller.signal.aborted) return;
          setError(e instanceof Error ? e.message : String(e));
        } finally {
          if (!controller.signal.aborted) {
            setIsHydratingFull(false);
          }
        }
      }
    } catch (e) {
      if (controller.signal.aborted) return;
      setError(e instanceof Error ? e.message : String(e));
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    return () => {
      abortRef.current?.abort();
    };
  }, [load]);

  return { catalog, changelog, loading, isHydratingFull, error, reload: load };
}
