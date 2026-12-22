// @vitest-environment jsdom
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { hydrateCatalog, type LoadedCatalog } from '../data/loadCatalog';
import { getCatalogAnalytics, InsightsView } from '../components/InsightsView';
import type { CatalogMeta } from '../types/catalog';

const { filterAndSortSpy } = vi.hoisted(() => ({
  filterAndSortSpy: vi.fn(),
}));

vi.mock('../data/searchEngine', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../data/searchEngine')>();
  return {
    ...actual,
    filterAndSortRepos: (...args: Parameters<typeof actual.filterAndSortRepos>) => {
      filterAndSortSpy(...args);
      return actual.filterAndSortRepos(...args);
    },
  };
});

let mockCatalog: LoadedCatalog;

vi.mock('../hooks/useCatalog', () => ({
  useCatalog: () => ({
    catalog: mockCatalog,
    changelog: null,
    loading: false,
    error: null,
    reload: vi.fn(),
  }),
}));

import { App } from '../App';

function buildTestCatalog(count = 70): LoadedCatalog {
  const meta: CatalogMeta = {
    v: 2,
    generated_at: '2026-01-01T00:00:00Z',
    next_scheduled_sync: '2026-01-08T00:00:00Z',
    run_mode: 'full',
    total_repos: count,
    total_candidates_scanned: count,
    filtered_out_count: 0,
    weekly_new_count: 5,
    weekly_rising_count: 5,
    niche_gems_count: 10,
    domains: [
      {
        id: 'core',
        name_zh: '核心领域',
        name_en: 'Core Domain',
        desc_zh: '核心测试领域',
        desc_en: 'Core test domain',
        icon: 'cpu',
        count,
        subcategories: [
          { id: 'core-sub', name_zh: '子类', name_en: 'Subcategory', count },
        ],
      },
    ],
    platforms: [
      { id: 'github', name_zh: 'GitHub', name_en: 'GitHub', count },
    ],
    languages: [
      { name: 'Python', count },
    ],
    licenses: [
      { name: 'MIT', count },
    ],
    sources: ['github_search'],
    channel_stats: { github_search: count },
  };

  const rows = Array.from({ length: count }, (_, i) => [
    `org/solver-repo-${i}`,
    `Differential equation solver package ${i}`,
    1000 - i * 10,
    50 + i,
    0,
    0,
    10 + i,
    `2025-01-${String((i % 28) + 1).padStart(2, '0')}`,
    0,
    0,
    1,
    [0],
    1,
    ['solver', 'differential'],
    'https://example.org',
    'v1.0.0',
    i % 15,
    90 - (i % 50),
    0,
    `https://github.com/org/solver-repo-${i}`,
    '',
  ]);

  return hydrateCatalog(meta, { v: 2, fields: [], rows }, {});
}

function setNativeInputValue(input: HTMLInputElement, value: string) {
  const descriptor = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  descriptor?.set?.call(input, value);
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

describe('Catalog UI performance optimizations', () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
    mockCatalog = buildTestCatalog(70);
    filterAndSortSpy.mockClear();
    window.history.replaceState(null, '', '/?ui=en');
    Element.prototype.scrollIntoView = vi.fn();
    window.scrollTo = vi.fn();
    HTMLCanvasElement.prototype.getContext = vi.fn(() => null) as unknown as typeof HTMLCanvasElement.prototype.getContext;
    if (!window.matchMedia) {
      window.matchMedia = vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      }));
    }
    container = document.createElement('div');
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => {
      root.unmount();
    });
    container.remove();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('does not rerun filterAndSortRepos when page, pageSize, or viewMode changes', () => {
    act(() => {
      root.render(<App />);
    });

    const initialCalls = filterAndSortSpy.mock.calls.length;
    expect(initialCalls).toBe(1);

    // 1. Change page (click Next page button)
    const nextBtn = container.querySelector('button[aria-label="Next"]') as HTMLButtonElement | null;
    expect(nextBtn).not.toBeNull();
    act(() => {
      nextBtn!.click();
    });
    expect(filterAndSortSpy).toHaveBeenCalledTimes(initialCalls);

    // 2. Change pageSize (click 60 per page)
    const pageSize60Btn = container.querySelector('button[aria-label="Per page 60"]') as HTMLButtonElement | null;
    expect(pageSize60Btn).not.toBeNull();
    act(() => {
      pageSize60Btn!.click();
    });
    expect(filterAndSortSpy).toHaveBeenCalledTimes(initialCalls);

    // 3. Change viewMode (switch to Grid view)
    const gridBtn = container.querySelector('[aria-label="Grid view"]') as HTMLElement | null;
    expect(gridBtn).not.toBeNull();
    act(() => {
      gridBtn!.click();
    });
    expect(filterAndSortSpy).toHaveBeenCalledTimes(initialCalls);

    // Sanity check: changing a sort/facet field DOES rerun filterAndSortRepos
    const sortSelect = container.querySelector('select[aria-label="Sort"]') as HTMLSelectElement | null;
    expect(sortSelect).not.toBeNull();
    act(() => {
      sortSelect!.value = 'stars';
      sortSelect!.dispatchEvent(new Event('change', { bubbles: true }));
    });
    expect(filterAndSortSpy).toHaveBeenCalledTimes(initialCalls + 1);
  });

  it('debounces rapid typing in Hero search while keeping input immediate and respecting external resets', async () => {
    vi.useFakeTimers();
    const replaceStateSpy = vi.spyOn(window.history, 'replaceState');

    act(() => {
      root.render(<App />);
    });

    const initialFilterCalls = filterAndSortSpy.mock.calls.length;
    replaceStateSpy.mockClear();

    const searchInput = container.querySelector('input[inputmode="search"]') as HTMLInputElement | null;
    expect(searchInput).not.toBeNull();

    const keystrokes = ['s', 'so', 'sol', 'solv', 'solve', 'solver'];
    for (const text of keystrokes) {
      await act(async () => {
        setNativeInputValue(searchInput!, text);
        vi.advanceTimersByTime(25);
        await Promise.resolve();
      });
      // Input reflects each keystroke immediately
      expect(searchInput!.value).toBe(text);
    }

    // Before debounce settles, neither filterAndSortRepos nor replaceState has fired for the typing burst
    expect(filterAndSortSpy).toHaveBeenCalledTimes(initialFilterCalls);
    expect(replaceStateSpy).toHaveBeenCalledTimes(0);

    // After debounce delay, filtering and URL update run once (far fewer than 6 keystrokes)
    await act(async () => {
      vi.advanceTimersByTime(200);
      await Promise.resolve();
    });
    expect(filterAndSortSpy).toHaveBeenCalledTimes(initialFilterCalls + 1);
    expect(replaceStateSpy).toHaveBeenCalledTimes(1);
    expect(filterAndSortSpy.mock.calls.at(-1)?.[1].q).toBe('solver');

    // Type again and trigger external Reset before debounce fires: pending query must be cancelled
    await act(async () => {
      setNativeInputValue(searchInput!, 'solver-stale');
      vi.advanceTimersByTime(50);
      await Promise.resolve();
    });
    expect(searchInput!.value).toBe('solver-stale');

    const resetBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Reset'),
    );
    expect(resetBtn).toBeDefined();
    await act(async () => {
      resetBtn!.click();
      await Promise.resolve();
    });
    expect(searchInput!.value).toBe('');

    const callsAfterReset = filterAndSortSpy.mock.calls.length;
    await act(async () => {
      vi.advanceTimersByTime(300);
      await Promise.resolve();
    });
    // Stale debounced query must never overwrite the reset
    expect(searchInput!.value).toBe('');
    expect(filterAndSortSpy).toHaveBeenCalledTimes(callsAfterReset);

    // Browser Back/Forward (popstate) immediately syncs local input and cancels pending debounce
    await act(async () => {
      setNativeInputValue(searchInput!, 'pending-before-back');
      vi.advanceTimersByTime(50);
      await Promise.resolve();
    });
    await act(async () => {
      window.history.replaceState(null, '', '/?ui=en&q=restored');
      window.dispatchEvent(new PopStateEvent('popstate'));
      await Promise.resolve();
    });
    expect(searchInput!.value).toBe('restored');
    const callsAfterPop = filterAndSortSpy.mock.calls.length;
    await act(async () => {
      vi.advanceTimersByTime(300);
      await Promise.resolve();
    });
    expect(searchInput!.value).toBe('restored');
    expect(filterAndSortSpy).toHaveBeenCalledTimes(callsAfterPop);

    // Unmounting while a debounce timer is pending cancels the timer
    await act(async () => {
      setNativeInputValue(searchInput!, 'pending-before-unmount');
      vi.advanceTimersByTime(50);
      await Promise.resolve();
    });
    const callsBeforeUnmount = filterAndSortSpy.mock.calls.length;
    replaceStateSpy.mockClear();
    act(() => {
      root.unmount();
    });
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(filterAndSortSpy).toHaveBeenCalledTimes(callsBeforeUnmount);
    expect(replaceStateSpy).toHaveBeenCalledTimes(0);
  });

  it('attaches the global keydown listener once on mount instead of reattaching on rerenders', () => {
    const addSpy = vi.spyOn(window, 'addEventListener');
    const removeSpy = vi.spyOn(window, 'removeEventListener');

    act(() => {
      root.render(<App />);
    });

    const keydownAdds = () => addSpy.mock.calls.filter(([type]) => type === 'keydown').length;
    const keydownRemoves = () => removeSpy.mock.calls.filter(([type]) => type === 'keydown').length;

    expect(keydownAdds()).toBe(1);
    expect(keydownRemoves()).toBe(0);

    // Trigger multiple App re-renders (page change, pageSize change, sort change)
    const nextBtn = container.querySelector('button[aria-label="Next"]') as HTMLButtonElement;
    const pageSize60Btn = container.querySelector('button[aria-label="Per page 60"]') as HTMLButtonElement;
    act(() => {
      nextBtn.click();
    });
    act(() => {
      pageSize60Btn.click();
    });

    expect(keydownAdds()).toBe(1);
    expect(keydownRemoves()).toBe(0);
  });

  it('reuses cached WeakMap analytics when InsightsView unmounts and remounts with the same catalog', () => {
    const catalog = buildTestCatalog(40);
    const filterSpy = vi.spyOn(catalog.repos, 'filter');
    const mapSpy = vi.spyOn(catalog.repos, 'map');

    const props = {
      catalog,
      lang: 'en' as const,
      onFilterPlatform: vi.fn(),
      onFilterDomain: vi.fn(),
      onFilterLang: vi.fn(),
      onFilterSource: vi.fn(),
      onFilterLicense: vi.fn(),
    };

    // First mount computes analytics
    act(() => {
      root.render(<InsightsView {...props} />);
    });
    expect(filterSpy).toHaveBeenCalledTimes(1);
    expect(mapSpy).toHaveBeenCalledTimes(1);
    const firstAnalytics = getCatalogAnalytics(catalog);

    // Unmount and remount with the same catalog reference
    act(() => {
      root.unmount();
    });
    filterSpy.mockClear();
    mapSpy.mockClear();

    root = createRoot(container);
    act(() => {
      root.render(<InsightsView {...props} />);
    });

    // Cached analytics reused without scanning or resorting catalog.repos
    expect(filterSpy).toHaveBeenCalledTimes(0);
    expect(mapSpy).toHaveBeenCalledTimes(0);
    expect(getCatalogAnalytics(catalog)).toBe(firstAnalytics);

    // A distinct catalog reference computes its own analytics object
    const otherCatalog = buildTestCatalog(20);
    expect(getCatalogAnalytics(otherCatalog)).not.toBe(firstAnalytics);
  });
});
