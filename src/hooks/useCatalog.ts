import { useCallback, useEffect, useState } from 'react';
import { fetchCatalogData, type LoadedCatalog } from '../data/loadCatalog';
import type { WeeklyChangelog } from '../types/catalog';

export function useCatalog() {
  const [catalog, setCatalog] = useState<LoadedCatalog | null>(null);
  const [changelog, setChangelog] = useState<WeeklyChangelog | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchCatalogData();
      setCatalog(data.catalog);
      setChangelog(data.changelog);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return { catalog, changelog, loading, error, reload: load };
}
