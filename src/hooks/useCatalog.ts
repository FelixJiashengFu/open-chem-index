import { useCallback, useEffect, useRef, useState } from 'react';
import {
  clearWeeklyChangelogCache,
  fetchCatalogData,
  fetchWeeklyChangelog,
  type LoadedCatalog,
} from '../data/loadCatalog';
import type { WeeklyChangelog } from '../types/catalog';

interface CatalogState {
  catalog: LoadedCatalog | null;
  previewing: boolean;
  error: string | null;
}

const EMPTY: CatalogState = { catalog: null, previewing: false, error: null };

export function useCatalog(enablePreview = true, loadWeekly = false) {
  const [state, setState] = useState<CatalogState>(EMPTY);
  const [changelog, setChangelog] = useState<WeeklyChangelog | null>(null);
  const [changelogLoading, setChangelogLoading] = useState(false);
  const [reloadNonce, setReloadNonce] = useState(0);
  const abortRef = useRef<AbortController | null>(null);
  const changelogAbortRef = useRef<AbortController | null>(null);
  const previewOnMount = useRef(enablePreview);

  const load = useCallback(async (requestPreview: boolean, resetChangelog = false) => {
    abortRef.current?.abort();
    changelogAbortRef.current?.abort();
    if (resetChangelog) {
      clearWeeklyChangelogCache();
    }
    const controller = new AbortController();
    abortRef.current = controller;
    setState(EMPTY);
    setChangelog(null);
    setChangelogLoading(false);
    try {
      const data = await fetchCatalogData(
        controller.signal,
        requestPreview ? (catalog) => {
          setState({ ...EMPTY, catalog, previewing: true });
        } : undefined,
      );
      if (controller.signal.aborted) return;
      setState({ ...EMPTY, ...data });
    } catch (e) {
      if (controller.signal.aborted) return;
      setState({ ...EMPTY, error: e instanceof Error ? e.message : String(e) });
    }
  }, []);

  useEffect(() => {
    void load(previewOnMount.current);
    return () => {
      abortRef.current?.abort();
      changelogAbortRef.current?.abort();
    };
  }, [load]);

  const meta = state.catalog?.meta ?? null;
  const snapshotKey = meta?.generated_at ?? null;

  useEffect(() => {
    if (!loadWeekly || !meta) return;
    changelogAbortRef.current?.abort();
    const controller = new AbortController();
    changelogAbortRef.current = controller;
    setChangelogLoading(true);
    void fetchWeeklyChangelog(meta, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setChangelog(data);
        setChangelogLoading(false);
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        setChangelog(null);
        setChangelogLoading(false);
      });
    return () => {
      controller.abort();
    };
  }, [loadWeekly, snapshotKey, reloadNonce]);

  const reload = useCallback(() => {
    setReloadNonce((n) => n + 1);
    return load(enablePreview, true);
  }, [load, enablePreview]);

  return {
    catalog: state.catalog,
    changelog,
    changelogLoading,
    loading: !state.catalog && state.error === null,
    isHydratingFull: state.previewing,
    error: state.error,
    reload,
  };
}
