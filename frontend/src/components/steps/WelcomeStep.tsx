/**
 * Step 1 — Welcome + methodology.
 *
 * Explains that the wizard implements:
 *   - Osterwalder & Pigneur's Business Model Canvas (2010)
 *   - Osterwalder et al.'s Value Proposition Design (2014)
 *   - Bland & Osterwalder's "Testing Business Ideas" experiment library (2019)
 *   - The "3 Types of Fit" scoring (problem-solution, product-market, business-model)
 *
 * And that the plan's numbers, asked in the block each belongs to, become a
 * projection with the country's own taxes, wages and expected inflation,
 * evaluated by POST /api/v1/canvas/plan.
 */

import { WizardFooter, Card, TextField, NumberField } from "../ui";
import { useWizard } from "../../lib/wizardStore";

export interface StepProps {
  goNext: () => void;
  goBack?: () => void;
}

const OUTCOMES: [string, string][] = [
  ["Tu lienzo", "Los nueve bloques de tu modelo de negocio, con tus palabras. Lo ves llenarse mientras respondes."],
  [
    "Tu plan",
    "El caso central año por año, 2.000 escenarios con tus rangos y la variable que más mueve el resultado.",
  ],
  [
    "Los chequeos",
    "Tu plan frente al salario mínimo, la inflación, el margen de empresas listadas y la supervivencia de empresas nuevas del país, cada uno con su fuente.",
  ],
];

export function WelcomeStep({ goNext }: StepProps) {
  const { state, dispatch, draft } = useWizard();
  const canContinue = state.business_name.trim().length > 0;

  return (
    <div>
      <header className="mb-12">
        <p className="eyebrow mb-5">seis países · impuestos, salarios e inflación de cada uno · código abierto</p>
        <h1 className="max-w-[14em] text-4xl font-medium leading-[1.02] tracking-[-0.02em] text-navy-900 md:text-[3.6rem]">
          Explica tu negocio en un lienzo. Míralo en números.
        </h1>
        <p className="mt-6 max-w-[34em] text-lg text-navy-700">
          Respondes bloque por bloque: a quién le vendes, qué le resuelves, cómo llegas y cuánto cuesta. Con las reglas
          de tu país, el motor convierte esas respuestas en un plan y te muestra dónde tus supuestos se apartan de las
          referencias.
        </p>
      </header>

      <ol className="mb-12 border-t border-navy-200">
        {OUTCOMES.map(([title, text], i) => (
          <li key={title} className="grid grid-cols-[2.2rem_minmax(0,1fr)] gap-x-4 gap-y-1 border-b border-navy-100 py-4 md:grid-cols-[2.2rem_13rem_minmax(0,1fr)]">
            <span className="pt-1 font-mono text-xs text-navy-400">0{i + 1}</span>
            <span className="text-lg font-medium leading-snug text-navy-900">{title}</span>
            <span className="col-start-2 text-sm text-navy-600 md:col-start-3">{text}</span>
          </li>
        ))}
      </ol>

      <Card title="Empecemos" subtitle="Tres datos para fijar las reglas del plan.">
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <TextField
            label="Nombre del negocio"
            value={state.business_name}
            onChange={(v) =>
              dispatch({
                type: "SET_IDENTITY",
                payload: { ...state, business_name: v },
              })
            }
            placeholder="Ej. Cafetal SAS"
            error={!canContinue ? "Requerido para continuar" : undefined}
          />
          <div>
            <label className="label">País</label>
            <select
              className="input"
              value={state.country}
              onChange={(e) =>
                dispatch({
                  type: "SET_IDENTITY",
                  payload: {
                    ...state,
                    country: e.target.value as typeof state.country,
                  },
                })
              }
            >
              <option value="AR">Argentina</option>
              <option value="BR">Brasil</option>
              <option value="CL">Chile</option>
              <option value="CO">Colombia</option>
              <option value="MX">México</option>
              <option value="PE">Perú</option>
            </select>
            <p className="mt-1 text-xs text-navy-500">
              Define la moneda, los impuestos, el salario mínimo, la inflación esperada y las referencias con que se compara tu plan.
            </p>
          </div>
          <NumberField
            label="Horizonte de proyección (años)"
            value={state.horizon_years}
            onChange={(v) =>
              dispatch({
                type: "SET_IDENTITY",
                payload: {
                  ...state,
                  horizon_years: Math.max(3, Math.min(10, Math.round(v))),
                },
              })
            }
            min={3}
            max={10}
            step={1}
            hint="De 3 a 10 años. Después del último año el motor supone que el negocio sigue creciendo con la inflación esperada."
          />
        </div>
      </Card>

      <p className="mt-8 max-w-3xl font-mono text-2xs leading-relaxed text-navy-500">
        Método: Business Model Canvas (Osterwalder y Pigneur, 2010; <a className="underline" href="https://www.strategyzer.com/" target="_blank" rel="noreferrer">strategyzer.com</a>), encaje y experimentos de Testing Business Ideas
        (Bland y Osterwalder, 2019), y flujo de caja descontado con simulación de Monte Carlo.
      </p>

      <div className="mt-6 flex flex-wrap items-baseline justify-between gap-3 text-xs text-navy-500">
        {draft === "saved" ? (
          <p className="max-w-2xl">
            Tus respuestas quedan guardadas en este navegador, sin vencimiento, hasta que las borres: quien use este
            mismo navegador puede verlas. Cada paso las guarda al pasar al siguiente. No se envían a ningún lado hasta
            que calculas el plan.
          </p>
        ) : (
          <p className="max-w-2xl text-amber-700">
            Este navegador no permite guardar el borrador: si recargas o cierras la pestaña, se pierden las respuestas.
          </p>
        )}
        <button
          type="button"
          className="btn-ghost"
          onClick={() => {
            const ok = window.confirm(
              "¿Borrar las respuestas guardadas y empezar de nuevo? Un resultado ya calculado puede seguir en el historial de esta pestaña hasta que la cierres.",
            );
            if (ok) dispatch({ type: "RESET" });
          }}
        >
          Borrar respuestas y empezar de nuevo
        </button>
      </div>

      <WizardFooter onNext={goNext} nextDisabled={!canContinue} />
    </div>
  );
}
