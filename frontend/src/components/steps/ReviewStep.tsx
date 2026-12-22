/**
 * Step 10 — Review + submit.
 *
 * Shows the two fit scores of the canvas and a summary of the financial plan,
 * then sends the questionnaire to POST /api/v1/canvas/plan when the user
 * clicks "Calcular plan". The response is forwarded to the Results page via
 * React Router state.
 */

import { useMutation } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { useMemo } from "react";

import { Card, ProgressBar, StepHeader, WizardFooter, StatTile } from "../ui";
import { useWizard, computeCanvasFitScores } from "../../lib/wizardStore";
import { planProblems, toQuestionnaire } from "../../lib/plan";
import type { StepProps } from "./WelcomeStep";
import { count, formatNumber, money } from "../../lib/format";
import { api, describeApiError, type PlanEvaluation } from "../../api/client";

const pct = (v: number) => formatNumber(v, 2);
const CONFIDENCE_LABEL = { low: "baja", medium: "media", high: "alta" } as const;

export function ReviewStep({ goBack }: StepProps) {
  const { state } = useWizard();
  const navigate = useNavigate();
  const plan = state.plan;

  // The canvas fits are computed here; the business-model fit comes back with the plan.
  const fits = useMemo(() => computeCanvasFitScores(state), [state]);

  const problems = useMemo(() => planProblems(plan), [plan]);
  const questionnaire = useMemo(
    () =>
      toQuestionnaire(
        { business_name: state.business_name, country: state.country, horizon_years: state.horizon_years, industry: state.industry },
        plan,
      ),
    [state.business_name, state.country, state.horizon_years, state.industry, plan],
  );

  const mutation = useMutation<PlanEvaluation, Error>({
    mutationFn: () => api.evaluatePlan(questionnaire, 2000, 0),
  });
  // Callbacks given to mutate() do not run once the step is left, so a late answer cannot redirect.
  const calculate = () =>
    mutation.mutate(undefined, { onSuccess: (resp) => navigate("/results", { state: { plan: resp, model: state } }) });

  const customersYear1 = [plan.penetration_min_pct, plan.penetration_max_pct].map((p) => (plan.segment_size * p) / 100);

  return (
    <div>
      <StepHeader
        step={10}
        total={11}
        title="Revisión y encaje"
        subtitle="Encaje según tu lienzo y resumen de los supuestos del plan. Al calcular, el motor proyecta el caso central, simula 2.000 escenarios, compara el plan con referencias externas y calcula el encaje de modelo de negocio con las cifras del plan."
      />

      <Card
        title="Encaje del lienzo"
        subtitle="Puntajes heurísticos de lo escrito: lo que necesita tu cliente, lo que le frustra y el beneficio que busca, más la propuesta de valor y los canales. El tercer encaje, de modelo de negocio, sale del plan al calcular."
        className="mb-6"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {fits.map((fit) => (
            <div key={fit.fit_type}>
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-semibold text-navy-800">
                  {fit.fit_type === "problem_solution"
                    ? "Problema-Solución"
                    : fit.fit_type === "product_market"
                      ? "Producto-Mercado"
                      : "Modelo de Negocio"}
                </span>
                <span
                  className={`badge ${
                    fit.confidence === "high"
                      ? "bg-accent-50 text-accent-700"
                      : fit.confidence === "medium"
                        ? "bg-amber-50 text-amber-700"
                        : "bg-red-50 text-red-700"
                  }`}
                >
                  confianza {CONFIDENCE_LABEL[fit.confidence]}
                </span>
              </div>
              <ProgressBar value={fit.score} tone={fit.score >= 70 ? "accent" : fit.score >= 40 ? "amber" : "red"} />
              <ul className="mt-3 space-y-1 text-xs text-navy-600">
                {fit.notes.slice(0, 4).map((n, i) => (
                  <li key={i} className="leading-snug">— {n}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </Card>

      <Card
        title={`Plan de ${state.business_name || "(sin nombre)"}`}
        subtitle={`País: ${state.country}. Horizonte: ${state.horizon_years} años. Industria de referencia: ${state.industry || "ninguna"}.`}
        className="mb-6"
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <StatTile label="Segmento" value={count(plan.segment_size)} hint={plan.segment_source || "fuente sin indicar"} />
          <StatTile
            label="Clientes del año 1"
            value={`${count(customersYear1[0])} a ${count(customersYear1[1])}`}
            hint={`Penetración ${pct(plan.penetration_min_pct)} % a ${pct(plan.penetration_max_pct)} %, techo ${pct(plan.penetration_ceiling_pct)} %`}
          />
          <StatTile label="Precio por unidad" value={money(plan.price)} hint={`Costo variable ${pct(plan.variable_cost_pct)} % del precio`} />
          <StatTile label="Activos" value={plan.assets.length} hint="clases y cantidades en el paso 7" />
          <StatTile label="Cargos" value={plan.staff.length} hint="salario mensual más aportes y prestaciones del país" />
          <StatTile label="Deuda" value={`${pct(plan.debt_pct)} %`} hint={`Tasa ${pct(plan.loan_rate_pct)} % e.a., retorno exigido ${pct(plan.required_return_pct)} %`} />
        </div>
      </Card>

      {problems.length > 0 && (
        <div className="card p-4 mb-6 border-amber-200 bg-amber-50/40">
          <p className="text-sm font-semibold text-amber-800 mb-2">Completa estas respuestas antes de calcular:</p>
          <ul className="text-sm text-amber-800 space-y-1">
            {problems.map((p) => <li key={p}>— {p}</li>)}
          </ul>
        </div>
      )}

      {mutation.isError && (
        <div className="card p-4 mb-6 border-red-200 bg-red-50/40">
          <p className="text-sm text-red-700">El motor rechazó el plan: {describeApiError(mutation.error)}</p>
          <p className="text-xs text-red-600 mt-1">Si dice que no hay conexión, verifica que el backend esté corriendo en {api.baseUrl}.</p>
        </div>
      )}

      <WizardFooter
        onBack={goBack}
        onNext={calculate}
        nextLabel={mutation.isPending ? "Calculando..." : "Calcular plan"}
        nextDisabled={mutation.isPending || problems.length > 0}
      />
    </div>
  );
}
