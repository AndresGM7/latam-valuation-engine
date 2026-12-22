/**
 * One-at-a-time sensitivity as a tornado: for each driver, the change of the
 * net present value from the central case when the driver takes its low and
 * its high value. Both bars start at zero, on one explicit scale whose ticks
 * are drawn from the same function as the bars.
 */

import { formatNumber, money } from "../lib/format";

export interface TornadoRow {
  driver: string;
  /** Change of the net present value at the driver's low value. */
  low: number;
  /** Change at the driver's high value. */
  high: number;
}

const ROW = 38;
const TOP = 8;
const LABEL_W = 250;
const WIDTH = 720;
const RIGHT = 16;

/** A round bound at or above `m` (1, 2, 2.5 or 5 times a power of ten), so the ticks read cleanly. */
export function niceBound(m: number): number {
  if (!(m > 0) || !Number.isFinite(m)) return 1;
  const p = 10 ** Math.floor(Math.log10(m));
  return ([1, 2, 2.5, 5, 10].find((k) => k * p >= m) ?? 10) * p;
}

export function Tornado({ rows, currency }: { rows: TornadoRow[]; currency: string }) {
  const bound = niceBound(Math.max(...rows.flatMap((r) => [Math.abs(r.low), Math.abs(r.high)])));
  const plotW = WIDTH - LABEL_W - RIGHT;
  const x = (v: number) => LABEL_W + plotW / 2 + (v / bound) * (plotW / 2);
  const height = TOP + rows.length * ROW + 30;
  // Swings under ten currency units keep two decimals, so distinct ticks never all read 0.
  const label = (v: number) => formatNumber(v, bound < 10 ? 2 : 0);
  // Long amounts (billions and up) keep three ticks so their labels do not overlap.
  const ticks = label(-bound).length > 14 ? [-bound, 0, bound] : [-bound, -bound / 2, 0, bound / 2, bound];
  const bar = (v: number) => ({ x: Math.min(x(0), x(v)), width: Math.abs(x(v) - x(0)) });

  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${height}`}
      className="block h-auto w-full min-w-[560px] overflow-visible font-mono"
      role="img"
      aria-label={`Cambio del valor presente neto en ${currency} por variable, respecto del caso central; los valores están en la lista de abajo.`}
    >
      {ticks.map((t) => (
        <g key={t}>
          <line x1={x(t)} x2={x(t)} y1={TOP - 4} y2={TOP + rows.length * ROW} className={t === 0 ? "stroke-navy-600" : "stroke-navy-100"} />
          <text x={x(t)} y={height - 8} textAnchor="middle" className="fill-navy-400 text-[10.5px]" data-tick={t}>
            {label(t)}
          </text>
        </g>
      ))}
      {rows.map((r, i) => {
        const y = TOP + i * ROW;
        const lo = bar(r.low);
        const hi = bar(r.high);
        return (
          <g key={r.driver}>
            <text x={LABEL_W - 14} y={y + ROW / 2 + 4} textAnchor="end" className="fill-navy-600 text-[11.5px]">
              {r.driver}
            </text>
            <rect x={lo.x} y={y + 8} width={lo.width} height={ROW - 16} className="fill-navy-300" data-value={r.low}>
              <title>{`Valor bajo: ${money(r.low)} ${currency}`}</title>
            </rect>
            <rect x={hi.x} y={y + 8} width={hi.width} height={ROW - 16} className="fill-navy-900" data-value={r.high}>
              <title>{`Valor alto: ${money(r.high)} ${currency}`}</title>
            </rect>
          </g>
        );
      })}
    </svg>
  );
}
