import type { FilterState, RepoRecord } from '../types/catalog';
import type { LoadedCatalog, SearchTextChunk } from './loadCatalog';
import { safeHttpUrl } from './safeUrl';

const SYSTEMS_LANGS = new Set(['rust', 'julia', 'c++', 'c', 'zig', 'fortran']);

const SYNONYM_GROUPS: string[][] = [
  ['dft', '密度泛函', '密度泛函理论'],
  ['nmr', '核磁', '核磁共振'],
  ['mass spectrometry', '质谱', 'mzml'],
  ['molecular dynamics', '分子动力学'],
  ['mlip', 'interatomic potential', '机器学习势'],
  ['mof', 'metal-organic framework', '金属有机框架'],
  ['zeolite', '沸石', '分子筛'],
  ['xrd', 'powder diffraction', 'x射线衍射'],
  ['eis', 'impedance', '电化学阻抗谱'],
  ['cv', 'cyclic voltammetry', '循环伏安'],
  ['docking', '分子对接'],
  ['retrosynthesis', '逆合成'],
  ['catalysis', '催化'],
  ['battery', '锂电池', '电池'],
  ['eln', 'electronic lab notebook', '电子实验记录本'],
  ['polymer', '高分子', '聚合物'],
  ['raman', '拉曼'],
  ['xps', '光电子能谱'],
  ['xas', 'xanes', 'exafs'],
  ['calphad', '相图'],
  ['smiles', 'inchi', 'selfies'],
  ['alphafold', 'co-folding', '蛋白折叠'],
  ['admet', '药代动力学'],
  ['qsar', '构效关系'],
  ['force field', '力场'],
  ['thermodynamics', '热力学'],
  ['kinetics', '动力学'],
  ['chromatography', 'hplc', '色谱'],
  ['crystallography', '晶体学'],
  ['quantum computing', 'vqe', '量子计算'],
  ['electrocatalysis', 'fuel cell', '电催化', '燃料电池'],
  ['self-driving lab', '自动驾驶实验室', '自驱动实验室'],
  ['free energy', 'alchemical', '自由能'],
  ['protonation', 'pka'],
  ['rna', 'dna', '核酸'],
  ['glycan', '糖化学', '糖链'],
  ['solvation', '溶剂化'],
  ['phonon', '声子'],
  ['xtb', 'dftb', '紧束缚'],
  ['chemdraw', 'cdxml'],
];

const SYNONYM_MAP = new Map<string, string[]>();
for (const group of SYNONYM_GROUPS) {
  for (const term of group) {
    const existing = SYNONYM_MAP.get(term) || [];
    for (const peer of group) {
      if (peer !== term && !existing.includes(peer)) existing.push(peer);
    }
    SYNONYM_MAP.set(term, existing);
  }
}

interface ParsedQuery {
  termGroups: string[][];
  negTerms: string[];
  opLang: string;
  opLicense: string;
  opPlatform: string;
  opDomainBit: number;
  opDomainImpossible: boolean;
  starsMin: number;
  starsMax: number;
  excludeArchivedOp: boolean;
}

function parseSearchQuery(rawQ: string, catalog: LoadedCatalog): ParsedQuery {
  const parsed: ParsedQuery = {
    termGroups: [],
    negTerms: [],
    opLang: '',
    opLicense: '',
    opPlatform: '',
    opDomainBit: 0,
    opDomainImpossible: false,
    starsMin: -1,
    starsMax: Infinity,
    excludeArchivedOp: false,
  };
  const trimmed = rawQ.trim();
  if (!trimmed) return parsed;

  const tokens: string[] = [];
  const tokenRe = /"([^"]+)"|(\S+)/g;
  let m: RegExpExecArray | null;
  while ((m = tokenRe.exec(trimmed)) !== null) {
    const val = (m[1] ?? m[2] ?? '').trim().toLowerCase();
    if (val) tokens.push(val);
  }

  for (const tok of tokens) {
    if (tok === '-archived' || tok === 'is:unarchived') {
      parsed.excludeArchivedOp = true;
      continue;
    }
    const colonIdx = tok.indexOf(':');
    if (colonIdx > 0 && !tok.startsWith('-')) {
      const op = tok.slice(0, colonIdx);
      const val = tok.slice(colonIdx + 1);
      if (val) {
        if (op === 'lang' || op === 'language') {
          parsed.opLang = val === 'cpp' ? 'c++' : val === 'js' ? 'javascript' : val === 'ts' ? 'typescript' : val;
          continue;
        }
        if (op === 'license' || op === 'lic') {
          parsed.opLicense = val;
          continue;
        }
        if (op === 'platform' || op === 'plat') {
          parsed.opPlatform = val;
          continue;
        }
        if (op === 'domain' || op === 'dom') {
          let domIdx = catalog.domainIdxById[val];
          if (domIdx === undefined) {
            const found = catalog.meta.domains.find(
              (d) => d.id.includes(val) || d.name_en.toLowerCase().includes(val) || d.name_zh.toLowerCase().includes(val),
            );
            if (found) domIdx = catalog.domainIdxById[found.id];
          }
          if (domIdx !== undefined) {
            parsed.opDomainBit = 1 << domIdx;
          } else {
            parsed.opDomainImpossible = true;
          }
          continue;
        }
        if (op === 'stars' || op === 'star') {
          const sm = /^(>=|<=|>|<)?(\d+)$/.exec(val);
          if (sm) {
            const cmp = sm[1] || '>=';
            const n = Number(sm[2]);
            if (cmp === '>') parsed.starsMin = Math.max(parsed.starsMin, n + 1);
            else if (cmp === '>=') parsed.starsMin = Math.max(parsed.starsMin, n);
            else if (cmp === '<') parsed.starsMax = Math.min(parsed.starsMax, n - 1);
            else if (cmp === '<=') parsed.starsMax = Math.min(parsed.starsMax, n);
            continue;
          }
        }
      }
    }

    if (tok.startsWith('-') && tok.length > 1) {
      parsed.negTerms.push(tok.slice(1));
      continue;
    }

    const syns = SYNONYM_MAP.get(tok);
    parsed.termGroups.push(syns ? [tok, ...syns] : [tok]);
  }

  return parsed;
}

export const DEFAULT_FILTERS: FilterState = {
  q: '',
  domain: '',
  sub: '',
  platform: '',
  preset: 'all',
  lang: '',
  stars: 'all',
  freshness: 'all',
  hideArchived: true,
  source: '',
  license: '',
  sort: 'quality',
  viewMode: 'list',
  page: 1,
  pageSize: 30,
};

interface CompiledTermGroup {
  /** Variants left after dropping any that contain a shorter variant */
  minimal: string[];
  textHit: Uint8Array;
  domBits: number;
  subHit: Uint8Array;
  anySub: boolean;
  platHit: Uint8Array;
  srcBits: number;
  langHit: Uint8Array;
  /** False when no field, subfield, platform, registry or language label matched: only textHit counts */
  anyLabel: boolean;
}

/** Sets out[id] = 1 for every record whose own text contains needle: one native scan per chunk. */
function markTextHits(chunks: SearchTextChunk[], needle: string, out: Uint8Array): void {
  const wideNeedle = /[^\u0000-\u00ff]/.test(needle);
  for (let c = 0; c < chunks.length; c++) {
    const { text, starts, ids, wide } = chunks[c];
    if (wideNeedle && !wide) continue;
    const last = starts.length - 1;
    let pos = text.indexOf(needle);
    while (pos !== -1) {
      let lo = 0;
      let hi = last;
      while (lo < hi) {
        const mid = (lo + hi + 1) >> 1;
        if (starts[mid] <= pos) lo = mid;
        else hi = mid - 1;
      }
      out[ids[lo]] = 1;
      if (lo === last) break;
      pos = text.indexOf(needle, starts[lo + 1]);
    }
  }
}

function anyVariantIn(label: string, variants: string[]): boolean {
  for (let v = 0; v < variants.length; v++) {
    if (label.includes(variants[v])) return true;
  }
  return false;
}

/** Record id's own text, as a slice of its chunk (no copy in V8). */
function recordTextOf(catalog: LoadedCatalog, id: number): string {
  const chunk = catalog.searchText[catalog.textChunk[id]];
  const k = catalog.textSlot[id];
  const end = k + 1 < chunk.starts.length ? chunk.starts[k + 1] - 1 : chunk.text.length;
  return chunk.text.slice(chunk.starts[k], end);
}

// Narrow to candidate records once they are under 1/6 of the catalog: per-record tests beat a full scan there
const NARROW_SCAN_RATIO = 6;

let candidateScratch = new Int32Array(0);
function getCandidateBuffer(len: number): Int32Array {
  if (candidateScratch.length < len) candidateScratch = new Int32Array(len);
  return candidateScratch;
}

function collectMetadataCandidates(
  list: RepoRecord[],
  buf: Int32Array,
  excludeArchived: boolean,
  hasOtherMetaFilter: boolean,
  domBit: number,
  opDomainBit: number,
  subIdx: number | undefined,
  platIdx: number | undefined,
  opPlatIdx: number | undefined,
  srcBit: number,
  langFilterIdx: number,
  langFilterStr: string,
  opLang: string,
  licFilter: string,
  opLicense: string,
  hasStarOp: boolean,
  starsMin: number,
  starsMax: number,
  preset: FilterState['preset'],
  starsBucket: FilterState['stars'],
  maxPushed: number,
): number {
  let n = 0;
  if (!hasOtherMetaFilter) {
    for (let i = 0; i < list.length; i++) {
      if (!list[i].isArchived) buf[n++] = i;
    }
    return n;
  }
  for (let i = 0; i < list.length; i++) {
    const r = list[i];
    if (excludeArchived && r.isArchived) continue;
    if (domBit && (r.domMask & domBit) === 0) continue;
    if (opDomainBit && (r.domMask & opDomainBit) === 0) continue;
    if (subIdx !== undefined && !r.subIdxs.includes(subIdx)) continue;
    if (platIdx !== undefined && r.platformIdx !== platIdx) continue;
    if (opPlatIdx !== undefined && r.platformIdx !== opPlatIdx) continue;
    if (srcBit && (r.srcMask & srcBit) === 0) continue;
    if (langFilterIdx >= 0 && r.langIdx !== langFilterIdx) continue;
    if (langFilterStr && r.langLower !== langFilterStr) continue;
    if (opLang && (opLang.length < 3 ? r.langLower !== opLang : !r.langLower.includes(opLang))) continue;
    if (licFilter && r.licenseLower !== licFilter) continue;
    if (opLicense && r.licenseLower !== opLicense && !r.licenseLower.includes(opLicense)) continue;
    // `stars` holds citations for papers: star filters only apply to repository stars / likes.
    const sv = r.metric === 'citations' ? -1 : r.stars;
    if (hasStarOp && (sv < 0 || sv < starsMin || sv > starsMax)) continue;
    if (preset !== 'all') {
      switch (preset) {
        case 'beyond-github':
          if (!r.isNonGithub) continue;
          break;
        case 'niche':
          if (!r.isNicheGem) continue;
          break;
        case 'new':
          if (!r.isNew) continue;
          break;
        case 'active90':
          if (r.pushedDays > 90 || r.isArchived) continue;
          break;
        case 'joss':
          if (!r.isJoss) continue;
          break;
        case 'systems':
          if (!SYSTEMS_LANGS.has(r.langLower)) continue;
          break;
        case 'awesome':
          if (!r.isAwesome) continue;
          break;
      }
    }
    if (starsBucket !== 'all') {
      switch (starsBucket) {
        case '500+':
          if (sv < 500) continue;
          break;
        case '100-499':
          if (sv < 100 || sv > 499) continue;
          break;
        case '20-99':
          if (sv < 20 || sv > 99) continue;
          break;
        case '1-19':
          if (sv < 1 || sv > 19) continue;
          break;
      }
    }
    if (r.pushedDays > maxPushed) continue;
    buf[n++] = r.id;
  }
  return n;
}

/** A record matches a term group through a label (field, subfield, platform, registry, language) or its text. */
function groupMatches(cg: CompiledTermGroup, r: RepoRecord): boolean {
  const effDom = r.domMask !== 0 ? r.domMask : 1 << r.primaryDomIdx;
  if (
    (cg.domBits & effDom) !== 0 ||
    cg.platHit[r.platformIdx] === 1 ||
    (cg.srcBits & r.srcMask) !== 0 ||
    cg.langHit[r.langIdx] === 1
  ) {
    return true;
  }
  if (cg.anySub) {
    for (let k = 0; k < r.subIdxs.length; k++) {
      if (cg.subHit[r.subIdxs[k]] === 1) return true;
    }
  }
  return cg.textHit[r.id] === 1;
}

function compileTermGroup(
  variants: string[],
  catalog: LoadedCatalog,
  candidates: Int32Array | null,
): CompiledTermGroup {
  const labels = catalog.searchLabels;
  // A variant that contains another variant only matches records the shorter one already matches
  const minimal = variants.filter((v, i) => !variants.some((u, j) => j !== i && u !== v && v.includes(u)));
  const textHit = new Uint8Array(catalog.repos.length);
  if (candidates === null) {
    for (const v of minimal) markTextHits(catalog.searchText, v, textHit);
  } else {
    const isWide = minimal.map((v) => /[^\u0000-\u00ff]/.test(v));
    const chunks = catalog.searchText;
    const textChunk = catalog.textChunk;
    const textSlot = catalog.textSlot;
    for (let c = 0; c < candidates.length; c++) {
      const id = candidates[c];
      const chunk = chunks[textChunk[id]];
      const k = textSlot[id];
      const end = k + 1 < chunk.starts.length ? chunk.starts[k + 1] - 1 : chunk.text.length;
      const text = chunk.text.slice(chunk.starts[k], end);
      for (let v = 0; v < minimal.length; v++) {
        if (isWide[v] && !chunk.wide) continue;
        if (text.includes(minimal[v])) {
          textHit[id] = 1;
          break;
        }
      }
    }
  }
  let domBits = 0;
  for (let i = 0; i < labels.domains.length; i++) {
    if (anyVariantIn(labels.domains[i], variants)) domBits |= 1 << i;
  }
  const subHit = new Uint8Array(labels.subs.length);
  let anySub = false;
  for (let i = 0; i < labels.subs.length; i++) {
    if (anyVariantIn(labels.subs[i], variants)) {
      subHit[i] = 1;
      anySub = true;
    }
  }
  const platHit = new Uint8Array(labels.platforms.length);
  let anyPlat = false;
  for (let i = 0; i < labels.platforms.length; i++) {
    if (anyVariantIn(labels.platforms[i], variants)) {
      platHit[i] = 1;
      anyPlat = true;
    }
  }
  let srcBits = 0;
  for (let i = 0; i < labels.registrySources.length; i++) {
    const entry = labels.registrySources[i];
    if (anyVariantIn(entry.token, variants)) srcBits |= entry.bit;
  }
  const langHit = new Uint8Array(labels.langs.length);
  let anyLang = false;
  for (let i = 0; i < labels.langs.length; i++) {
    if (anyVariantIn(labels.langs[i], variants)) {
      langHit[i] = 1;
      anyLang = true;
    }
  }
  const anyLabel = domBits !== 0 || anySub || srcBits !== 0 || anyPlat || anyLang;
  return { minimal, textHit, domBits, subHit, anySub, platHit, srcBits, langHit, anyLabel };
}

export function filterAndSortRepos(catalog: LoadedCatalog, filters: FilterState): RepoRecord[] {
  const pq = parseSearchQuery(filters.q, catalog);
  if (pq.opDomainImpossible) return [];

  const domIdx = filters.domain ? catalog.domainIdxById[filters.domain] : undefined;
  const domBit = domIdx !== undefined ? 1 << domIdx : 0;

  const subIdx = filters.sub ? catalog.subIdxById[filters.sub] : undefined;

  let platIdx: number | undefined;
  if (filters.platform) {
    platIdx = catalog.platformIdxById[filters.platform];
    if (platIdx === undefined) return [];
  }

  let opPlatIdx: number | undefined;
  if (pq.opPlatform) {
    opPlatIdx = catalog.platformIdxById[pq.opPlatform];
    if (opPlatIdx === undefined) {
      const matchedPlat = catalog.platforms.find((p) => p.id.includes(pq.opPlatform));
      if (matchedPlat) opPlatIdx = catalog.platformIdxById[matchedPlat.id];
      else return [];
    }
  }

  const srcIdx = filters.source ? catalog.sourceIdxById[filters.source] : undefined;
  const srcBit = srcIdx !== undefined ? 1 << srcIdx : 0;

  const langFilter = filters.lang ? filters.lang.toLowerCase() : '';
  let langFilterIdx = -1;
  let langFilterStr = '';
  if (langFilter) {
    const langs = catalog.searchLabels.langs;
    const idx = langs.indexOf(langFilter);
    if (idx === -1) {
      if (langFilter !== 'other') return [];
      langFilterStr = langFilter;
    } else if (langFilter !== 'other' && langs.lastIndexOf(langFilter) === idx) {
      langFilterIdx = idx;
    } else {
      langFilterStr = langFilter;
    }
  }
  const licFilter = filters.license ? filters.license.toLowerCase() : '';

  const out: RepoRecord[] = [];
  const list = catalog.repos;
  const termGroupCount = pq.termGroups.length;
  const negCount = pq.negTerms.length;
  const hasStarOp = pq.starsMin >= 0 || pq.starsMax < Infinity;
  const excludeArchived = filters.hideArchived || pq.excludeArchivedOp;
  const hasOtherMetaFilter =
    domBit !== 0 ||
    pq.opDomainBit !== 0 ||
    subIdx !== undefined ||
    platIdx !== undefined ||
    opPlatIdx !== undefined ||
    srcBit !== 0 ||
    langFilter !== '' ||
    pq.opLang !== '' ||
    licFilter !== '' ||
    pq.opLicense !== '' ||
    hasStarOp ||
    filters.preset !== 'all' ||
    filters.stars !== 'all' ||
    filters.freshness !== 'all';
  const hasMetaFilter = excludeArchived || hasOtherMetaFilter;

  const preset = filters.preset;
  const starsBucket = filters.stars;
  const freshness = filters.freshness;
  const maxPushed =
    freshness === '30d' ? 30 : freshness === '180d' ? 180 : freshness === '365d' ? 365 : Infinity;

  if (termGroupCount === 0 && negCount === 0) {
    if (!hasMetaFilter) {
      for (let i = 0; i < list.length; i++) out.push(list[i]);
    } else {
      const buf = getCandidateBuffer(list.length);
      const n = collectMetadataCandidates(
        list, buf, excludeArchived, hasOtherMetaFilter, domBit, pq.opDomainBit, subIdx, platIdx, opPlatIdx, srcBit,
        langFilterIdx, langFilterStr, pq.opLang, licFilter, pq.opLicense, hasStarOp, pq.starsMin, pq.starsMax,
        preset, starsBucket, maxPushed,
      );
      for (let i = 0; i < n; i++) out.push(list[buf[i]]);
    }
  } else {
    let candidates: Int32Array | null = null;
    const deferredArchiveOnly = excludeArchived && !hasOtherMetaFilter;
    if (hasOtherMetaFilter) {
      const buf = getCandidateBuffer(list.length);
      const n = collectMetadataCandidates(
        list, buf, excludeArchived, hasOtherMetaFilter, domBit, pq.opDomainBit, subIdx, platIdx, opPlatIdx, srcBit,
        langFilterIdx, langFilterStr, pq.opLang, licFilter, pq.opLicense, hasStarOp, pq.starsMin, pq.starsMax,
        preset, starsBucket, maxPushed,
      );
      if (n === 0) return [];
      candidates = buf.subarray(0, n);
    } else if (deferredArchiveOnly) {
      let anyActive = false;
      for (let i = 0; i < list.length; i++) {
        if (!list[i].isArchived) {
          anyActive = true;
          break;
        }
      }
      if (!anyActive) return [];
    }

    for (let g = 0; g < termGroupCount; g++) {
      const narrow = candidates !== null && candidates.length * NARROW_SCAN_RATIO < list.length;
      const cg = compileTermGroup(pq.termGroups[g], catalog, narrow ? candidates : null);
      if (candidates === null) {
        const buf = getCandidateBuffer(list.length);
        let n = 0;
        if (!cg.anyLabel) {
          const hit = cg.textHit;
          if (deferredArchiveOnly) {
            for (let id = 0; id < hit.length; id++) {
              if (hit[id] === 1 && !list[id].isArchived) buf[n++] = id;
            }
          } else {
            for (let id = 0; id < hit.length; id++) {
              if (hit[id] === 1) buf[n++] = id;
            }
          }
        } else if (deferredArchiveOnly) {
          for (let i = 0; i < list.length; i++) {
            const r = list[i];
            if (!r.isArchived && groupMatches(cg, r)) buf[n++] = r.id;
          }
        } else {
          for (let i = 0; i < list.length; i++) {
            if (groupMatches(cg, list[i])) buf[n++] = list[i].id;
          }
        }
        if (n === 0) return [];
        candidates = buf.subarray(0, n);
      } else {
        let n = 0;
        if (!cg.anyLabel) {
          const hit = cg.textHit;
          for (let c = 0; c < candidates.length; c++) {
            const id = candidates[c];
            if (hit[id] === 1) candidates[n++] = id;
          }
        } else {
          for (let c = 0; c < candidates.length; c++) {
            const id = candidates[c];
            if (groupMatches(cg, list[id])) candidates[n++] = id;
          }
        }
        if (n === 0) return [];
        candidates = candidates.subarray(0, n);
      }
    }

    if (negCount > 0) {
      if (candidates !== null && candidates.length * NARROW_SCAN_RATIO < list.length) {
        let n = 0;
        for (let c = 0; c < candidates.length; c++) {
          const id = candidates[c];
          const text = recordTextOf(catalog, id);
          let excluded = false;
          for (let k = 0; k < negCount; k++) {
            if (text.includes(pq.negTerms[k])) {
              excluded = true;
              break;
            }
          }
          if (!excluded) candidates[n++] = id;
        }
        if (n === 0) return [];
        candidates = candidates.subarray(0, n);
      } else {
        const negHit = new Uint8Array(list.length);
        for (const neg of pq.negTerms) markTextHits(catalog.searchText, neg, negHit);
        if (candidates !== null) {
          let n = 0;
          for (let c = 0; c < candidates.length; c++) {
            const id = candidates[c];
            if (negHit[id] !== 1) candidates[n++] = id;
          }
          if (n === 0) return [];
          candidates = candidates.subarray(0, n);
        } else if (deferredArchiveOnly) {
          for (let i = 0; i < list.length; i++) {
            const r = list[i];
            if (negHit[r.id] !== 1 && !r.isArchived) out.push(r);
          }
        } else {
          for (let i = 0; i < list.length; i++) {
            const r = list[i];
            if (negHit[r.id] !== 1) out.push(r);
          }
        }
      }
    }

    if (candidates !== null) {
      for (let c = 0; c < candidates.length; c++) {
        out.push(list[candidates[c]]);
      }
    }
  }

  // Sort
  if (filters.sort === 'quality') {
    if (termGroupCount === 0) {
      // Already pre-sorted by quality desc
      return out;
    }
    // Precompute relevance boost once per match (O(M)) for instant sorting on 20k+ catalogs
    const primaryTerms = pq.termGroups.map((g) => g[0]);
    const qJoined = primaryTerms.join(' ');
    const slashQ = `/${qJoined}`;
    const boost = new Uint8Array(list.length);
    for (let i = 0; i < out.length; i++) {
      const r = out[i];
      let b = 0;
      if (r.fullNameLower === qJoined || r.fullNameLower.endsWith(slashQ)) {
        b += 60;
      } else if (r.fullNameLower.includes(qJoined)) {
        b += 40;
      }
      let nameHits = 0;
      let directAll = true;
      for (let t = 0; t < termGroupCount; t++) {
        const primary = pq.termGroups[t][0];
        if (r.fullNameLower.includes(primary)) {
          nameHits++;
        } else if (!r.descLower.includes(primary) && !r.topicsLower.includes(primary) && !r.langLower.includes(primary)) {
          directAll = false;
        }
      }
      b += nameHits > 3 ? 30 : nameHits * 10;
      if (directAll) b += 15;
      if (r.id >= 0 && r.id < boost.length) {
        boost[r.id] = b;
      }
    }
    out.sort((a, b) => {
      const diff = boost[b.id] - boost[a.id];
      if (diff !== 0) return diff;
      return b.quality - a.quality || b.stars - a.stars;
    });
  } else if (filters.sort === 'stars') {
    // Stars and citations are different units: rank repository stars/likes first, papers by citations after.
    const starOf = (r: RepoRecord) => (r.metric === 'citations' ? -1 : r.stars);
    out.sort((a, b) => starOf(b) - starOf(a) || b.quality - a.quality);
  } else if (filters.sort === 'citations') {
    const citeOf = (r: RepoRecord) => (r.metric === 'citations' ? r.stars : -1);
    out.sort((a, b) => citeOf(b) - citeOf(a) || b.quality - a.quality);
  } else if (filters.sort === 'pushed') {
    out.sort((a, b) => a.pushedDays - b.pushedDays || b.stars - a.stars);
  } else if (filters.sort === 'rising') {
    out.sort((a, b) => b.starsDelta - a.starsDelta || a.pushedDays - b.pushedDays || b.stars - a.stars);
  } else if (filters.sort === 'created') {
    out.sort((a, b) => b.createdDateNum - a.createdDateNum || b.stars - a.stars);
  } else if (filters.sort === 'name') {
    // Plain code-unit order: localeCompare costs ~100+ ms on large catalogs
    out.sort((a, b) => (a.fullNameLower < b.fullNameLower ? -1 : a.fullNameLower > b.fullNameLower ? 1 : 0));
  }

  return out;
}

export function findSimilarRepos(catalog: LoadedCatalog, target: RepoRecord, limit = 6): RepoRecord[] {
  const targetSubSet = new Set(target.subIdxs);
  const scored: { repo: RepoRecord; sim: number }[] = [];

  for (const r of catalog.repos) {
    if (r.id === target.id) continue;
    let sim = 0;
    if (r.primaryDomIdx === target.primaryDomIdx) sim += 3;
    for (const s of r.subIdxs) {
      if (targetSubSet.has(s)) sim += 4;
    }
    if (sim > 0) {
      scored.push({ repo: r, sim: sim * 10 + Math.min(10, Math.log10(r.stars + 1) * 2) });
    }
  }

  scored.sort((a, b) => b.sim - a.sim);
  return scored.slice(0, limit).map((x) => x.repo);
}

/**
 * CSV for spreadsheets. Descriptions and names are crawled third-party text, so a cell that starts
 * with = + - @ (or a tab/CR) is prefixed with ' to stop Excel/Sheets from running it as a formula.
 * A UTF-8 BOM makes Excel read Chinese and other non-ASCII text correctly.
 */
export function exportReposAsCsv(catalog: LoadedCatalog, repos: RepoRecord[]): string {
  const esc = (raw: string) => {
    const v = /^[=+\-@\t\r]/.test(raw) ? `'${raw}` : raw;
    return `"${v.replace(/"/g, '""')}"`;
  };
  const lines = [
    'full_name,platform,url,stars,forks,language,license,primary_domain,release_tag,install_cmd,pushed_days_ago,description',
  ];
  for (const r of repos) {
    const dom = catalog.domainIdByIdx[r.primaryDomIdx] || '';
    lines.push(
      [
        esc(r.fullName),
        esc(r.platformId),
        esc(safeHttpUrl(r.url)),
        r.stars,
        r.forks,
        esc(r.language),
        esc(r.license),
        esc(dom),
        esc(r.releaseTag),
        esc(r.installCmd),
        r.pushedDays,
        esc(r.desc),
      ].join(',')
    );
  }
  return '\uFEFF' + lines.join('\r\n');
}
