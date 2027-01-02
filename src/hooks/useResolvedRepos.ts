import { useEffect, useMemo, useState } from 'react';
import type { LoadedCatalog } from '../data/loadCatalog';
import type { RepoRecord } from '../types/catalog';

const EMPTY_MAP = new Map<string, RepoRecord>();

export function useResolvedRepos(
  catalog: LoadedCatalog | null | undefined,
  names: readonly string[],
): { map: Map<string, RepoRecord>; loading: boolean } {
  const normalizedKey = useMemo(() => {
    const uniq = Array.from(new Set(names.map((n) => n.toLowerCase()).filter(Boolean)));
    uniq.sort();
    return uniq.join('\u0000');
  }, [names]);

  const normalizedNames = useMemo(
    () => (normalizedKey ? normalizedKey.split('\u0000') : []),
    [normalizedKey],
  );

  const workerClient = catalog?.workerClient;

  const syncResult = useMemo(() => {
    if (!catalog || normalizedNames.length === 0) {
      return { map: EMPTY_MAP, missing: false };
    }
    if (!workerClient) {
      return { map: catalog.repoByNameLower, missing: false };
    }
    const map = new Map<string, RepoRecord>();
    let missing = false;
    for (const n of normalizedNames) {
      const hit = workerClient.getCachedRepo(n);
      if (hit) map.set(n, hit);
      else missing = true;
    }
    return { map, missing };
  }, [catalog, workerClient, normalizedNames]);

  const [asyncState, setAsyncState] = useState<{
    catalog: LoadedCatalog | null;
    key: string;
    map: Map<string, RepoRecord>;
  } | null>(null);

  useEffect(() => {
    if (!catalog || !workerClient || normalizedNames.length === 0 || !syncResult.missing) {
      return;
    }
    let cancelled = false;
    workerClient
      .lookupByNames(normalizedNames)
      .then((resolved) => {
        if (!cancelled) {
          setAsyncState({ catalog, key: normalizedKey, map: resolved });
        }
      })
      .catch(() => {
        if (!cancelled) {
          setAsyncState({ catalog, key: normalizedKey, map: EMPTY_MAP });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [catalog, workerClient, normalizedKey, normalizedNames, syncResult.missing]);

  if (!catalog || normalizedNames.length === 0) {
    return { map: EMPTY_MAP, loading: false };
  }
  if (!workerClient || !syncResult.missing) {
    return { map: syncResult.map, loading: false };
  }
  if (asyncState && asyncState.catalog === catalog && asyncState.key === normalizedKey) {
    return { map: asyncState.map, loading: false };
  }
  return { map: syncResult.map, loading: true };
}
