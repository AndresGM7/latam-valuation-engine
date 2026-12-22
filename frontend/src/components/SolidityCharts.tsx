/**
 * Four charts of the plan's strength, from `solidity` in the response
 * (src/core/canvas/solidity.py): the loan split into capital and interest,
 * where each year's sales go, the value of the business over time in
 * nominal and in constant prices, and the value under other inflation.
 * Every chart is followed by a table in the results, so no figure depends
 * on color or on reading a scale.
 */

import { formatNumber } from "../lib/format";
import { compact } from "./MonthlyChart";
import type { PlanSolidity } from "../api/client";

const WIDTH = 720;
const LEFT = 78;
const RIGHT = 14;
const TOP = 10;
const plotW = WIDTH - LEFT - RIGHT;

export const COLORS = {
  capital: "#cfc8b9",
  interest: "#ff7b5c",
  cogs: "#6096ff",
  payroll: "#aa78ff",
  other: "#8a8474",
  distribution: "#4fb3a2",
  depreciation: "#62605a",
  taxes: "#ec6060",
  line: "#ece6d8",
  real: "#ff7b5c",
} as const;

function Legend({ items }: { items: { label: string; color: string }[] }) {
  return (
    <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 font-mono text-2xs text-navy-600">
      {items.map((i) => (
        <li key={i.label} className="inline-flex items-center gap-1.5">
          <i className="inline-block h-2 w-3 rounded-[2px]" style={{ background: i.color }} /> {i.label}
        </li>
      ))}
    </ul>
  );
}

const yearLabel = (t: number) => (t === 0 ? "hoy" : `año ${t}`);

/** Capital and interest stacked into each year's payment, and the balance still owed under it. */
export function AmortizationChart({ loan, currency }: { loan: PlanSolidity["loan"]; currency: string }) {
  const n = loan.payment.length;
  const barsH = 120;
  const lineH = 100;
  const cap = 16;
  const gap = 34;
  const top1 = TOP + cap;
  const height = top1 + barsH + gap + lineH + 26;
  const maxPay = Math.max(...loan.payment, 1);
  const maxBal = Math.max(...loan.balance, 1);
  const slot = plotW / n;
  const bw = Math.min(64, slot * 0.6);
  const cx = (t: number) => LEFT + (t - 0.5) * slot;
  const yBar = (v: number) => top1 + barsH - (v / maxPay) * barsH;
  const yBal = (v: number) => top1 + barsH + gap + lineH - (v / maxBal) * lineH;
  const balancePath = loan.balance
    .map((v, t) => `${t === 0 ? "M" : "L"}${(LEFT + (t / n) * plotW).toFixed(1)},${yBal(v).toFixed(1)}`)
    .join(" ");
  return (
    <>
      <svg
        viewBox={`0 0 ${WIDTH} ${height}`}
        className="block h-auto w-full min-w-[520px] overflow-visible font-mono"
        role="img"
        aria-label={`Crédito de ${compact(loan.disbursed)} ${currency}: cuota de cada año dividida en capital e intereses y saldo que queda por pagar. Los valores están en la tabla de abajo.`}
      >
        <text x={LEFT} y={TOP + 6} className="fill-navy-500 text-[10px]">cuota de cada año</text>
        <text x={LEFT - 8} y={top1 + 9} textAnchor="end" className="fill-navy-400 text-[10px]">{compact(maxPay)}</text>
        <text x={LEFT - 8} y={top1 + barsH} textAnchor="end" className="fill-navy-400 text-[10px]">0</text>
        {loan.payment.map((pay, i) => {
          const t = i + 1;
          const capH = (loan.principal[i] / maxPay) * barsH;
          const intH = (loan.interest[i] / maxPay) * barsH;
          return (
            <g key={t}>
              <rect x={cx(t) - bw / 2} y={yBar(loan.principal[i])} width={bw} height={capH} fill={COLORS.capital} />
              <rect x={cx(t) - bw / 2} y={yBar(pay)} width={bw} height={intH} fill={COLORS.interest} />
              <text x={cx(t)} y={top1 + barsH + 14} textAnchor="middle" className="fill-navy-400 text-[10px]">{yearLabel(t)}</text>
            </g>
          );
        })}
        <text x={LEFT} y={top1 + barsH + gap - 2} className="fill-navy-500 text-[10px]">saldo por pagar al final de cada año</text>
        <text x={LEFT - 8} y={yBal(maxBal) + 4} textAnchor="end" className="fill-navy-400 text-[10px]">{compact(maxBal)}</text>
        <text x={LEFT - 8} y={yBal(0) + 4} textAnchor="end" className="fill-navy-400 text-[10px]">0</text>
        <path d={balancePath} fill="none" stroke={COLORS.line} strokeWidth={1.6} />
        {loan.balance.map((v, t) => (
          <circle key={t} cx={LEFT + (t / n) * plotW} cy={yBal(v)} r={3} fill={COLORS.line} />
        ))}
        {loan.balance.map((_, t) => (
          <text key={t} x={LEFT + (t / n) * plotW} y={height - 6} textAnchor="middle" className="fill-navy-400 text-[10px]">{yearLabel(t)}</text>
        ))}
      </svg>
      <Legend items={[{ label: "capital", color: COLORS.capital }, { label: "intereses", color: COLORS.interest }]} />
    </>
  );
}

const COST_LINES: { key: keyof PlanSolidity["costs"]; label: string; color: string }[] = [
  { key: "cost_of_goods_sold", label: "costo variable de lo vendido", color: COLORS.cogs },
  { key: "payroll", label: "salarios y cargas", color: COLORS.payroll },
  { key: "other_operating", label: "otros gastos y publicidad", color: COLORS.other },
  { key: "distribution", label: "distribución y comisiones", color: COLORS.distribution },
  { key: "depreciation", label: "depreciación", color: COLORS.depreciation },
  { key: "interest", label: "intereses", color: COLORS.interest },
  { key: "taxes", label: "impuestos", color: COLORS.taxes },
];

export const COST_LABELS = Object.fromEntries(COST_LINES.map((l) => [l.key, l.label])) as Record<string, string>;
export const COST_KEYS = COST_LINES.map((l) => l.key);

/** Where each year's sales go. A mark shows the sales: the bar reaches it when there is a profit. */
export function CostStructureChart({ costs, revenue, currency }: { costs: PlanSolidity["costs"]; revenue: number[]; currency: string }) {
  const n = revenue.length;
  const h = 190;
  const height = TOP + h + 26;
  const totals = revenue.map((_, i) => COST_LINES.reduce((s, l) => s + costs[l.key][i], 0));
  const max = Math.max(...revenue, ...totals, 1);
  const slot = plotW / n;
  const bw = Math.min(64, slot * 0.6);
  const cx = (t: number) => LEFT + (t - 0.5) * slot;
  const y = (v: number) => TOP + h - (v / max) * h;
  return (
    <>
      <svg
        viewBox={`0 0 ${WIDTH} ${height}`}
        className="block h-auto w-full min-w-[520px] overflow-visible font-mono"
        role="img"
        aria-label={`Costos de cada año en ${currency}, por línea, frente a las ventas. Los valores están en la tabla de abajo.`}
      >
        <text x={LEFT - 8} y={TOP + 9} textAnchor="end" className="fill-navy-400 text-[10px]">{compact(max)}</text>
        <text x={LEFT - 8} y={TOP + h} textAnchor="end" className="fill-navy-400 text-[10px]">0</text>
        {revenue.map((_, i) => {
          let top = 0;
          return (
            <g key={i}>
              {COST_LINES.map((l) => {
                const v = costs[l.key][i];
                const rect = <rect key={l.key} x={cx(i + 1) - bw / 2} y={y(top + v)} width={bw} height={(v / max) * h} fill={l.color} />;
                top += v;
                return rect;
              })}
              <line x1={cx(i + 1) - bw / 2 - 5} x2={cx(i + 1) + bw / 2 + 5} y1={y(revenue[i])} y2={y(revenue[i])} stroke={COLORS.line} strokeWidth={2} strokeDasharray="4 2" />
              <text x={cx(i + 1)} y={height - 6} textAnchor="middle" className="fill-navy-400 text-[10px]">{yearLabel(i + 1)}</text>
            </g>
          );
        })}
      </svg>
      <Legend items={[...COST_LINES.map((l) => ({ label: l.label, color: l.color })), { label: "ventas (línea punteada)", color: COLORS.line }]} />
    </>
  );
}

/** The value of the business at the end of each year, as it is and in the prices of year 1. */
export function ValueChart({ value, currency }: { value: PlanSolidity["value"]; currency: string }) {
  const n = value.business.length - 1;
  const h = 170;
  const height = TOP + h + 26;
  const all = [...value.business, ...value.business_real];
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  const x = (t: number) => LEFT + (t / n) * plotW;
  const y = (v: number) => TOP + h - ((v - lo) / (hi - lo || 1)) * h;
  const zero = lo < 0 && hi > 0;
  const line = (series: number[]) => series.map((v, t) => `${t === 0 ? "M" : "L"}${x(t).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  return (
    <>
      <svg
        viewBox={`0 0 ${WIDTH} ${height}`}
        className="block h-auto w-full min-w-[520px] overflow-visible font-mono"
        role="img"
        aria-label={`Valor del negocio al final de cada año en ${currency}, a precios de cada año y a precios del año 1. Los valores están en la tabla de abajo.`}
      >
        <text x={LEFT - 8} y={y(hi) + 4} textAnchor="end" className="fill-navy-400 text-[10px]">{compact(hi)}</text>
        {hi !== lo && <text x={LEFT - 8} y={y(lo) + 4} textAnchor="end" className="fill-navy-400 text-[10px]">{compact(lo)}</text>}
        {zero && <line x1={LEFT} x2={WIDTH - RIGHT} y1={y(0)} y2={y(0)} stroke="#8a8474" strokeDasharray="3 3" />}
        <path d={line(value.business)} fill="none" stroke={COLORS.line} strokeWidth={1.8} />
        <path d={line(value.business_real)} fill="none" stroke={COLORS.real} strokeWidth={1.8} strokeDasharray="5 3" />
        {value.business.map((v, t) => (
          <g key={t}>
            <circle cx={x(t)} cy={y(v)} r={3} fill={COLORS.line} />
            <circle cx={x(t)} cy={y(value.business_real[t])} r={3} fill={COLORS.real} />
            <text x={x(t)} y={height - 6} textAnchor="middle" className="fill-navy-400 text-[10px]">{yearLabel(t)}</text>
          </g>
        ))}
      </svg>
      <Legend items={[{ label: "valor a precios de cada año", color: COLORS.line }, { label: "valor a precios del año 1", color: COLORS.real }]} />
    </>
  );
}

const shiftLabel = (s: number) => `${s > 0 ? "+" : s < 0 ? "−" : ""}${formatNumber(Math.abs(s) * 100, 0)} p. p.`;
export { shiftLabel };

/** Net present value if every year's inflation were a few points higher or lower. */
export function InflationChart({ rows, currency }: { rows: PlanSolidity["inflation"]; currency: string }) {
  const h = 160;
  const height = TOP + h + 26;
  const all = rows.flatMap((r) => [r.npv_rates_as_stated, r.npv_rates_adjusted]).filter((v): v is number => v !== null);
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  const pad = (hi - lo || Math.abs(hi) || 1) * 0.1;
  const inset = 28;
  const x = (i: number) => LEFT + inset + (rows.length === 1 ? (plotW - 2 * inset) / 2 : (i / (rows.length - 1)) * (plotW - 2 * inset));
  const y = (v: number) => TOP + h - ((v - (lo - pad)) / (hi - lo + 2 * pad)) * h;
  const line = (pick: (r: PlanSolidity["inflation"][number]) => number | null) => {
    let pen = "M";
    return rows
      .map((r, i) => {
        const v = pick(r);
        if (v === null) {
          pen = "M";
          return "";
        }
        const seg = `${pen}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
        pen = "L";
        return seg;
      })
      .join(" ");
  };
  return (
    <>
      <svg
        viewBox={`0 0 ${WIDTH} ${height}`}
        className="block h-auto w-full min-w-[520px] overflow-visible font-mono"
        role="img"
        aria-label={`Valor presente neto en ${currency} si la inflación de cada año fuera más alta o más baja, con las tasas como las indicaste y con las tasas ajustadas. Los valores están en la tabla de abajo.`}
      >
        <text x={LEFT - 8} y={y(hi) + 4} textAnchor="end" className="fill-navy-400 text-[10px]">{compact(hi)}</text>
        {hi !== lo && <text x={LEFT - 8} y={y(lo) + 4} textAnchor="end" className="fill-navy-400 text-[10px]">{compact(lo)}</text>}
        {lo < 0 && hi > 0 && <line x1={LEFT} x2={WIDTH - RIGHT} y1={y(0)} y2={y(0)} stroke="#8a8474" strokeDasharray="3 3" />}
        <path d={line((r) => r.npv_rates_as_stated)} fill="none" stroke={COLORS.line} strokeWidth={1.8} />
        <path d={line((r) => r.npv_rates_adjusted)} fill="none" stroke={COLORS.real} strokeWidth={1.8} strokeDasharray="5 3" />
        {rows.map((r, i) => (
          <g key={r.shift}>
            <circle cx={x(i)} cy={y(r.npv_rates_as_stated)} r={3} fill={COLORS.line} />
            {r.npv_rates_adjusted !== null && <circle cx={x(i)} cy={y(r.npv_rates_adjusted)} r={3} fill={COLORS.real} />}
            <text x={x(i)} y={height - 6} textAnchor="middle" className="fill-navy-400 text-[10px]">{shiftLabel(r.shift)}</text>
          </g>
        ))}
      </svg>
      <Legend items={[{ label: "tasas como las indicaste", color: COLORS.line }, { label: "tasas que se mueven con la inflación", color: COLORS.real }]} />
    </>
  );
}
