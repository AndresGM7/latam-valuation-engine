/**
 * The canvas map above every step and the list of steps beside it. The
 * canvas is the product, so it stays in sight while the user answers; the
 * block(s) of the current step are lit.
 *
 * Neither navigates: steps 2, 3, 4, 6 and 7 keep their answers when the user
 * presses "Siguiente", so a jump from here would drop what was typed.
 */

import { clsx } from "clsx";

import { BLOCK_GRID, BLOCK_STEP, BLOCK_TITLES, blockFill, type BlockId } from "../lib/canvasBlocks";
import { useLivePreview } from "../lib/livePreview";
import { useWizard } from "../lib/wizardStore";

export interface StepMeta {
  id: number;
  label: string;
  short: string;
}

export const WIZARD_STEPS: StepMeta[] = [
  { id: 1, label: "Tu negocio", short: "Inicio" },
  { id: 2, label: "Segmentos de clientes", short: "Clientes" },
  { id: 3, label: "Propuesta de valor", short: "Propuesta" },
  { id: 4, label: "Canales", short: "Canales" },
  { id: 5, label: "Relación con clientes", short: "Relación" },
  { id: 6, label: "Fuentes de ingreso", short: "Ingresos" },
  { id: 7, label: "Recursos, actividades y socios", short: "Recursos" },
  { id: 8, label: "Costos y financiación", short: "Costos" },
  { id: 9, label: "Experimentos", short: "Experimentos" },
  { id: 10, label: "Revisión y encaje", short: "Revisión" },
  { id: 11, label: "Resultados del plan", short: "Resultados" },
];

// Names that fit a block on a phone, where the map shows counts instead of entries.
const SHORT: Record<BlockId, string> = {
  partners: "socios",
  activities: "actividades",
  resources: "recursos",
  value: "propuesta",
  relationships: "relación",
  channels: "canales",
  segments: "clientes",
  costs: "costos",
  revenue: "ingresos",
};

const two = (n: number) => String(n).padStart(2, "0");
const MAX_ENTRIES = 3;

/** The canvas as the user has filled it so far; the block(s) of the current step are lit. */
export function CanvasMap({ current, className }: { current: number; className?: string }) {
  const { state } = useWizard();
  const fill = blockFill(state, useLivePreview());
  const blocks = Object.keys(BLOCK_GRID) as BlockId[];
  const described = blocks
    .map((b) => `${BLOCK_TITLES[b]}: ${fill[b].words.length ? fill[b].words.join(", ") : "vacío"}${fill[b].figures ? ", con cifras" : ""}`)
    .join(". ");

  return (
    <figure className={clsx("m-0", className)}>
      <p className="sr-only">Tu lienzo hasta ahora. {described}.</p>
      <div className="grid grid-cols-10 grid-rows-[repeat(3,minmax(44px,auto))] gap-1 sm:grid-rows-[repeat(3,minmax(76px,auto))]" aria-hidden="true">
        {blocks.map((b) => {
          const [col, colSpan, row, rowSpan] = BLOCK_GRID[b];
          const { words, figures } = fill[b];
          const lit = BLOCK_STEP[b] === current;
          const shown = words.slice(0, MAX_ENTRIES);
          return (
            <div
              key={b}
              style={{ gridColumn: `${col} / span ${colSpan}`, gridRow: `${row} / span ${rowSpan}` }}
              className={clsx(
                "relative flex min-w-0 flex-col gap-1 rounded-[3px] border px-1 py-1 transition-colors duration-500 sm:px-2.5 sm:py-2",
                lit ? "border-accent-500 bg-accent-500/[0.08] shadow-[0_0_24px_-8px_rgb(255_123_92/0.55)]" : words.length ? "border-navy-300 bg-navy-900/[0.05]" : "border-navy-100",
              )}
            >
              <span className={clsx("truncate font-mono text-[8.5px] leading-tight sm:text-2xs", lit ? "text-accent-600" : "text-navy-500")}>
                <span className="sm:hidden">{SHORT[b]}</span>
                <span className="hidden sm:inline">{BLOCK_TITLES[b]}</span>
              </span>
              {b === "costs" ? (
                <span className="hidden text-xs leading-snug text-navy-400 sm:block">resulta de los demás bloques y del país</span>
              ) : (
                <>
                  <span className={clsx("text-sm leading-none sm:hidden", words.length ? "text-navy-900" : "text-navy-300")}>
                    {words.length || "·"}
                  </span>
                  <ul className="hidden min-w-0 space-y-0.5 sm:block">
                    {shown.map((w, i) => (
                      <li key={`${i}-${w}`} className="truncate text-xs leading-snug text-navy-800">
                        {w}
                      </li>
                    ))}
                    {words.length > MAX_ENTRIES && <li className="font-mono text-2xs text-navy-500">+{words.length - MAX_ENTRIES} más</li>}
                    {words.length === 0 && <li className="text-xs text-navy-300">·</li>}
                  </ul>
                </>
              )}
              <span
                title={figures ? "Cifras del plan indicadas" : undefined}
                className={clsx(
                  "absolute bottom-1.5 right-1.5 h-[5px] w-[5px] rounded-full",
                  figures ? "bg-navy-900" : "border border-navy-300",
                )}
              />
            </div>
          );
        })}
      </div>
      <figcaption className="mt-2 flex flex-wrap items-center gap-x-5 gap-y-1 font-mono text-2xs text-navy-500">
        <span>tu lienzo hasta ahora</span>
        <span className="inline-flex items-center gap-1.5">
          <i className="inline-block h-[5px] w-[5px] rounded-full bg-navy-900" /> cifras del plan indicadas
        </span>
        <span className="inline-flex items-center gap-1.5">
          <i className="inline-block h-2 w-3 rounded-[2px] border border-accent-500" /> lo que respondes en este paso
        </span>
      </figcaption>
    </figure>
  );
}

/** The list of steps, beside the step on a wide screen (each step's header names it on a phone). */
export function Stepper({ current }: { current: number }) {
  return (
    <nav aria-label="Progreso" className="w-full">
      <ol className="hidden border-t border-navy-100 lg:block">
        {WIZARD_STEPS.map((step) => {
          const done = step.id < current;
          const active = step.id === current;
          return (
            <li
              key={step.id}
              aria-current={active ? "step" : undefined}
              className={clsx(
                "flex items-baseline gap-3 border-b border-navy-100 py-2 pl-0 transition-[padding,background-color] duration-300 motion-reduce:transition-none",
                active && "bg-accent-500/[0.07] pl-2",
              )}
            >
              <span className={clsx("w-5 font-mono text-2xs", active ? "text-accent-500" : "text-navy-400")}>{two(step.id)}</span>
              <span className={clsx("text-sm", active ? "text-navy-900" : done ? "text-navy-600" : "text-navy-400")}>
                {step.label}
              </span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
