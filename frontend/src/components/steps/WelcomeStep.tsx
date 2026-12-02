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

import { StepHeader, WizardFooter, Card, TextField, NumberField } from "../ui";
import { useWizard } from "../../lib/wizardStore";

export interface StepProps {
  goNext: () => void;
  goBack?: () => void;
}

export function WelcomeStep({ goNext }: StepProps) {
  const { state, dispatch, draft } = useWizard();
  const canContinue = state.business_name.trim().length > 0;

  return (
    <div>
      <StepHeader
        step={1}
        total={11}
        title="Bienvenida al CANVAS Wizard"
        subtitle="Una sesión estructurada que traduce tu modelo de negocio en un plan financiero: caso central, rango simulado y chequeos contra referencias del país. Es una estimación con tus supuestos, no un avalúo."
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        <Card title="1. Modelo de negocio" subtitle="Osterwalder & Pigneur (2010)">
          <p className="text-sm text-navy-600">
            Los 9 bloques del Business Model Canvas: segmentos, propuesta de valor,
            canales, relaciones, fuentes de ingreso, recursos clave, actividades
            clave, socios clave y estructura de costos.
          </p>
        </Card>
        <Card title="2. Propuesta de valor" subtitle="Osterwalder et al. (2014)">
          <p className="text-sm text-navy-600">
            El encaje entre los trabajos / pains / gains de tu cliente y los
            productos / pain relievers / gain creators de tu solución. Es el
            corazón del Value Proposition Design.
          </p>
        </Card>
        <Card
          title="3. Encaje + experimentos"
          subtitle="Bland & Osterwalder (2019)"
        >
          <p className="text-sm text-navy-600">
            3 tipos de encaje (problema-solución, producto-mercado, modelo de
            negocio) y la biblioteca de 44 experimentos para gathering evidence:
            customer interviews, concierge MVP, conjoint, etc.
          </p>
        </Card>
      </div>

      <Card title="Empecemos" subtitle="Datos básicos de tu emprendimiento">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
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

      <div className="mt-6 flex flex-wrap items-center justify-between gap-3 text-xs text-navy-500">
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
          className="btn-ghost text-xs"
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
