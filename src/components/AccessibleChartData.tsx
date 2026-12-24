import type { ReactNode } from 'react';

export interface AccessibleChartColumn {
  key: string;
  label: string;
}

export interface AccessibleChartRow {
  key: string;
  cells: readonly string[];
}

export interface AccessibleChartDataProps {
  summaryId: string;
  summary: string;
  caption: string;
  columns: readonly AccessibleChartColumn[];
  rows: readonly AccessibleChartRow[];
  children: ReactNode;
}

export function formatChartPercent(fraction: number): string {
  if (fraction <= 0) return '0%';
  if (fraction >= 1) return '100%';
  return `${(fraction * 100).toFixed(1)}%`;
}

export function sampleLorenzDeciles(lorenzPts: readonly [number, number][]): [number, number][] {
  if (lorenzPts.length <= 2) {
    return lorenzPts.map(([x, y]) => [x, y]);
  }
  const sampled: [number, number][] = [];
  const seen = new Set<number>();
  for (let d = 0; d <= 10; d++) {
    let bestIdx: number;
    if (d === 0) {
      bestIdx = 0;
    } else if (d === 10) {
      bestIdx = lorenzPts.length - 1;
    } else {
      const target = d / 10;
      bestIdx = 0;
      let bestDist = Infinity;
      for (let i = 0; i < lorenzPts.length; i++) {
        const dist = Math.abs(lorenzPts[i][0] - target);
        if (dist < bestDist) {
          bestDist = dist;
          bestIdx = i;
        }
      }
    }
    if (!seen.has(bestIdx)) {
      seen.add(bestIdx);
      const [fx, fy] = lorenzPts[bestIdx];
      sampled.push([fx, fy]);
    }
  }
  return sampled;
}

export interface HistogramTableData {
  rows: AccessibleChartRow[];
  peakRange: string;
  peakCount: number;
}

export function buildHistogramTableData(
  bins: readonly number[],
  totalRepos: number,
  locale: string,
): HistogramTableData {
  let peakIdx = 0;
  let peakCount = -1;
  const rows: AccessibleChartRow[] = bins.map((cnt, idx) => {
    const range = idx === 9 ? '90-100' : `${idx * 10}-${idx * 10 + 9}`;
    if (cnt > peakCount) {
      peakCount = cnt;
      peakIdx = idx;
    }
    const share = totalRepos > 0 ? ((cnt / totalRepos) * 100).toFixed(1) : '0.0';
    return {
      key: range,
      cells: [range, cnt.toLocaleString(locale), `${share}%`],
    };
  });
  return {
    rows,
    peakRange: rows[peakIdx]?.key ?? '0-9',
    peakCount: Math.max(0, peakCount),
  };
}

export function AccessibleChartData({
  summaryId,
  summary,
  caption,
  columns,
  rows,
  children,
}: AccessibleChartDataProps) {
  return (
    <div>
      <p id={summaryId} className="sr-only">
        {summary}
      </p>
      {children}
      <table className="sr-only">
        <caption>{caption}</caption>
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key} scope="col">
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key}>
              {row.cells.map((cell, idx) =>
                idx === 0 ? (
                  <th key={columns[idx]?.key ?? idx} scope="row">
                    {cell}
                  </th>
                ) : (
                  <td key={columns[idx]?.key ?? idx}>{cell}</td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
