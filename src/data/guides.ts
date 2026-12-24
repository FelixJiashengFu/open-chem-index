import type { Guide, PackageListing } from '../types/catalog';

let guidesPromise: Promise<Guide[]> | null = null;

/** The guides ship as their own chunk, fetched the first time someone needs them. */
export function loadGuides(): Promise<Guide[]> {
  if (!guidesPromise) {
    guidesPromise = import('../../data/guides.json')
      .then((mod) => (mod.default as { guides: Guide[] }).guides)
      .catch((err) => {
        guidesPromise = null;
        throw err;
      });
  }
  return guidesPromise;
}

/** Guides that recommend a tool, in guide order. */
export function guidesForTool(guides: Guide[], fullNameLower: string): Guide[] {
  return guides.filter((g) => g.steps.some((s) => s.tool.toLowerCase() === fullNameLower));
}

let packagesPromise: Promise<Map<string, PackageListing[]>> | null = null;

/** Registry listings folded into a tool's card (public/data/packages.json), keyed by lower-case full name. */
export function loadPackages(): Promise<Map<string, PackageListing[]>> {
  if (!packagesPromise) {
    packagesPromise = fetch('./data/packages.json')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status} (packages.json)`);
        return res.json() as Promise<{ packages?: Record<string, PackageListing[]> }>;
      })
      .then((data) => new Map(Object.entries(data.packages ?? {})))
      .catch((err) => {
        packagesPromise = null;
        throw err;
      });
  }
  return packagesPromise;
}
