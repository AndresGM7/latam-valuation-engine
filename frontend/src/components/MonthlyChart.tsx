/**
 * The plan month by month: sales as bars and the cash the business holds as a
 * line, both from the monthly view the engine returns (src/core/canvas/monthly.py).
 * The lowest point of the line is the most cash the business needs at any moment.
 */

import { formatNumber } from "../lib/format";
import { MONTH_NAMES } from "../lib/seasonality";

const WIDTH = 720;
const LEFT = 56;
const RIGHT = 12;
const BARS_H = 90;
const LINE_H = 130;
const GAP = 26;
const TOP = 6;

export const compact = (v: number): string => {
  const a = Math.abs(v);
  if (a >= 1e9) return `${formatNumber(v / 1e9, 1)} mil M`;
  if (a >= 1e6) return `${formatNumber(v / 1e6, 1)} M`;
  if (a >= 1e3) return `${formatNumber(v / 1e3, 0)} mil`;
  return formatNumber(v, 0);
};

export function MonthlyChart({
  revenue,
  cumulativeCash,
  lowMonth,
  currency,
}: {
  /** Month 0 first (always 0 in the revenue series), then months 1..12n. */
  revenue: number[];
  cumulativeCash: number[];
  lowMonth: number;
  currency: string;
}) {
  const months = revenue.length - 1;
  const plotW = WIDTH - LEFT - RIGHT;
  const x = (k: number) => LEFT + (k / months) * plotW;
  const barW = Math.max(1.5, plotW / months - 1);
  const maxRev = Math.max(...revenue, 1);
  const lo = Math.min(...cumulativeCash, 0);
  const hi = Math.max(...cumulativeCash, 0);
  const span = hi - lo || 1;
  const yLine = (v: number) => TOP + BARS_H + GAP + ((hi - v) / span) * LINE_H;
  const height = TOP + BARS_H + GAP + LINE_H + 22;
  const years = Math.floor(months / 12);
  const path = cumulativeCash.map((v, k) => `${k === 0 ? "M" : "L"}${x(k).toFixed(1)},${yLine(v).toFixed(1)}`).join(" ");

  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${height}`}
      className="block h-auto w-full min-w-[560px] overflow-visible font-mono"
      role="img"
      aria-label={`Ventas y caja mes a mes en ${currency}; el punto más bajo de la caja es ${compact(lo)} en el mes ${lowMonth}. Los valores del primer año están en la tabla de abajo.`}
    >
      <text x={LEFT - 8} y={TOP + 9} textAnchor="end" className="fill-navy-400 text-[10px]">{compact(Math.max(...revenue))}</text>
      <text x={LEFT - 8} y={TOP + BARS_H} textAnchor="end" className="fill-navy-400 text-[10px]">0</text>
      <text x={LEFT} y={TOP - 1} className="fill-navy-500 text-[10px]" />
      {revenue.slice(1).map((v, i) => (
        <rect
          key={i}
          x={x(i + 1) - barW / 2}
          y={TOP + BARS_H - (v / maxRev) * BARS_H}
          width={barW}
          height={(v / maxRev) * BARS_H}
          className="fill-navy-300"
        />
      ))}
      <text x={LEFT + 6} y={TOP + 9} className="fill-navy-500 text-[10px]">ventas del mes</text>

      <line x1={LEFT} x2={WIDTH - RIGHT} y1={yLine(0)} y2={yLine(0)} className="stroke-navy-400" strokeDasharray="3 3" />
      <text x={LEFT - 8} y={yLine(hi) + 4} textAnchor="end" className="fill-navy-400 text-[10px]">{compact(hi)}</text>
      {lo < 0 && <text x={LEFT - 8} y={yLine(lo) + 4} textAnchor="end" className="fill-navy-400 text-[10px]">{compact(lo)}</text>}
      <path d={path} fill="none" className="stroke-navy-900" strokeWidth={1.6} />
      {lo < 0 && (
        <g>
          <circle cx={x(lowMonth)} cy={yLine(lo)} r={4} className="fill-accent-500" />
          <text x={x(lowMonth) - 10} y={yLine(lo) - 32} textAnchor="end" className="fill-accent-600 text-[10.5px]">
            punto más bajo: mes {lowMonth}
          </text>
        </g>
      )}
      <text x={WIDTH - RIGHT} y={TOP + BARS_H + GAP - 6} textAnchor="end" className="fill-navy-500 text-[10px]">caja acumulada (línea punteada = 0)</text>

      {Array.from({ length: years + 1 }, (_, t) => (
        <g key={t}>
          <line x1={x(t * 12)} x2={x(t * 12)} y1={TOP} y2={TOP + BARS_H + GAP + LINE_H} className="stroke-navy-100" />
          <text x={x(t * 12)} y={height - 6} textAnchor="middle" className="fill-navy-400 text-[10px]">
            {t === 0 ? "inicio" : `año ${t}`}
          </text>
        </g>
      ))}
    </svg>
  );
}

export const monthName = (calendarMonth: number): string => MONTH_NAMES[calendarMonth - 1] ?? "";
