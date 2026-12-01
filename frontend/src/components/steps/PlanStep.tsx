/**
 * Step 8 — Financial plan.
 *
 * Asks what POST /api/v1/canvas/plan needs and the canvas does not hold:
 * market size and the share of it the business expects to win, unit
 * price, assets, people, monthly overheads, payment terms and financing.
 * Fields the canvas already holds can be copied in with one click.
 */

import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { api } from "../../api/client";
import {
  RELATION_PRESETS,
  ROTATION_PRESETS,
  planProblems,
  seedPlan,
  type Area,
  type AssetClass,
  type PlanAnswers,
} from "../../lib/plan";
import { canvasSeed, useWizard } from "../../lib/wizardStore";
import { Card, NumberField, StepHeader, TextField, WizardFooter } from "../ui";
import type { StepProps } from "./WelcomeStep";

const ASSET_CLASSES: { value: AssetClass; label: string }[] = [
  { value: "machinery", label: "Maquinaria y equipo" },
  { value: "computers", label: "Computadores" },
  { value: "furniture", label: "Muebles y enseres" },
  { value: "vehicles", label: "Vehículos" },
  { value: "buildings", label: "Edificaciones" },
];

const AREAS: { value: Area; label: string }[] = [
  { value: "production", label: "Producción" },
  { value: "admin", label: "Administración" },
  { value: "sales", label: "Ventas" },
];

function RangeFields({
  label,
  value,
  onChange,
  hint,
}: {
  label: string;
  value: [number, number];
  onChange: (v: [number, number]) => void;
  hint?: string;
}) {
  return (
    <div className="grid grid-cols-2 gap-3">
      <NumberField label={`${label}: mínimo`} value={value[0]} min={0} max={360} onChange={(v) => onChange([Math.round(v), value[1]])} suffix="días" hint={hint} />
      <NumberField label={`${label}: máximo`} value={value[1]} min={0} max={360} onChange={(v) => onChange([value[0], Math.round(v)])} suffix="días" />
    </div>
  );
}

const THIS_YEAR = new Date().getFullYear();
const FIRST_YEARS = Array.from({ length: 6 }, (_, i) => THIS_YEAR + i);

export function PlanStep({ goNext, goBack }: StepProps) {
  const { state, dispatch } = useWizard();
  const plan = state.plan;
  const set = (changes: Partial<PlanAnswers>) => dispatch({ type: "SET_PLAN", payload: { ...plan, ...changes } });

  const countries = useQuery({ queryKey: ["canvas-countries"], queryFn: api.listCountries, retry: 0 });
  const industries = useQuery({ queryKey: ["canvas-industries"], queryFn: api.listIndustries, retry: 0 });
  const currency = countries.data?.find((c) => c.country === state.country)?.currency ?? "moneda local";
  const problems = useMemo(() => planProblems(plan), [plan]);

  return (
    <div>
      <StepHeader
        step={8}
        total={11}
        title="Plan financiero"
        subtitle={`Lo que el motor necesita para convertir tu Canvas en un plan: cuánto mercado esperas ganar, a qué precio, con qué personas y activos, y cómo cobras y pagas. Todo en ${currency}. Precios, salarios y gastos son los del año 1; desde el año 2 el motor los ajusta por la inflación esperada de cada año.`}
      />

      <Card
        className="mb-6"
        title="Empezar desde tu Canvas"
        subtitle="Copia los dos porcentajes del Canvas: costo variable y costo de canales (como distribución y comisiones), y reemplaza los que tenga el plan. Los montos del Canvas están en USD por año; el plan los pide en moneda local, por unidad o por mes, así que no se copian."
        action={
          <button type="button" className="btn-secondary" onClick={() => set(seedPlan(plan, canvasSeed(state)))}>
            Copiar porcentajes del Canvas
          </button>
        }
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <label className="label">Industria de referencia (Damodaran)</label>
            <select
              className="input"
              value={state.industry}
              onChange={(e) => dispatch({ type: "SET_IDENTITY", payload: { ...state, industry: e.target.value } })}
            >
              <option value="">Sin industria</option>
              {(industries.data ?? []).map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
            <p className="mt-1 text-xs text-navy-500">
              Permite comparar tu retorno exigido con el de un inversionista diversificado y tu margen con el de
              empresas listadas del sector.
            </p>
          </div>
          <div>
            <label className="label">Año calendario del año 1</label>
            <select
              className="input"
              value={plan.first_year ?? ""}
              onChange={(e) => set({ first_year: e.target.value ? Number(e.target.value) : null })}
            >
              <option value="">Por defecto: el año siguiente a la revisión de los datos del país</option>
              {FIRST_YEARS.map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
            <p className="mt-1 text-xs text-navy-500">Ordena la inflación esperada y los impuestos por año.</p>
          </div>
        </div>
      </Card>

      <Card
        className="mb-6"
        title="Mercado"
        subtitle="La penetración es la parte del segmento que te compra. Nadie publica cuánto mercado gana un negocio nuevo: es tu supuesto, y el resultado muestra cuánto depende de él."
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <NumberField label="Tamaño del segmento" value={plan.segment_size} min={0} onChange={(v) => set({ segment_size: Math.round(v) })} suffix="personas o empresas" />
          <TextField label="Fuente del tamaño" value={plan.segment_source} onChange={(v) => set({ segment_source: v })} placeholder="Ej. DANE, proyección de población 2026" />
          <NumberField label="Penetración del año 1: mínima" value={plan.penetration_min_pct} min={0} max={100} step={0.1} onChange={(v) => set({ penetration_min_pct: v })} suffix="%" />
          <NumberField label="Penetración del año 1: máxima" value={plan.penetration_max_pct} min={0} max={100} step={0.1} onChange={(v) => set({ penetration_max_pct: v })} suffix="%" />
          <NumberField label="Techo de penetración" value={plan.penetration_ceiling_pct} min={0} max={100} step={0.1} onChange={(v) => set({ penetration_ceiling_pct: v })} suffix="%" hint="La parte del segmento que nunca superas en el horizonte." />
          <NumberField label="Compras por cliente al año" value={plan.purchases_per_customer_per_year} min={0} step={1} onChange={(v) => set({ purchases_per_customer_per_year: v })} />
          <NumberField label="Crecimiento anual de clientes: mínimo" value={plan.growth_min_pct} min={-99} step={1} onChange={(v) => set({ growth_min_pct: v })} suffix="%" />
          <NumberField label="Crecimiento anual de clientes: más probable" value={plan.growth_mode_pct} min={-99} step={1} onChange={(v) => set({ growth_mode_pct: v })} suffix="%" />
          <NumberField label="Crecimiento anual de clientes: máximo" value={plan.growth_max_pct} min={-99} step={1} onChange={(v) => set({ growth_max_pct: v })} suffix="%" />
          <NumberField label="Capacidad (opcional)" value={plan.capacity_units_per_year} min={0} onChange={(v) => set({ capacity_units_per_year: v })} suffix="unidades/año" hint="Lo máximo que puedes entregar. 0 = sin tope." />
        </div>
      </Card>

      <Card className="mb-6" title="Oferta" subtitle="Precio de una unidad sin impuestos a las ventas, y lo que cuesta entregarla.">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <NumberField label="Precio por unidad" value={plan.price} min={0} onChange={(v) => set({ price: v })} suffix={currency} />
          <NumberField label="Incertidumbre del precio" value={plan.price_uncertainty_pct} min={0} max={99} onChange={(v) => set({ price_uncertainty_pct: v })} suffix="± %" />
          <NumberField label="Costo variable" value={plan.variable_cost_pct} min={0} max={100} step={0.5} onChange={(v) => set({ variable_cost_pct: v })} suffix="% del precio" />
        </div>
      </Card>

      <Card
        className="mb-6"
        title="Activos"
        subtitle="Lo que hay que comprar. Se deprecian con la vida útil fiscal del país y se reponen al terminar."
        action={
          <button type="button" className="btn-secondary" disabled={plan.assets.length >= 50}
            onClick={() => set({ assets: [...plan.assets, { name: "", asset_class: "machinery", area: "production", quantity: 1, unit_cost: 0 }] })}>
            Agregar activo
          </button>
        }
      >
        {plan.assets.length === 0 && <p className="text-sm text-navy-500">Sin activos.</p>}
        <div className="space-y-4">
          {plan.assets.map((asset, i) => {
            const update = (changes: Partial<typeof asset>) =>
              set({ assets: plan.assets.map((a, j) => (j === i ? { ...a, ...changes } : a)) });
            return (
              <div key={i} className="grid grid-cols-1 md:grid-cols-6 gap-3 items-end">
                <div className="md:col-span-2">
                  <TextField label="Activo" value={asset.name} onChange={(v) => update({ name: v })} />
                </div>
                <div>
                  <label className="label">Clase</label>
                  <select className="input" value={asset.asset_class} onChange={(e) => update({ asset_class: e.target.value as AssetClass })}>
                    {ASSET_CLASSES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
                  </select>
                </div>
                <div>
                  <label className="label">Área</label>
                  <select className="input" value={asset.area} onChange={(e) => update({ area: e.target.value as Area })}>
                    {AREAS.map((a) => <option key={a.value} value={a.value}>{a.label}</option>)}
                  </select>
                </div>
                <NumberField label="Cantidad" value={asset.quantity} min={0} onChange={(v) => update({ quantity: Math.round(v) })} />
                <div className="flex gap-2 items-end">
                  <div className="flex-1">
                    <NumberField label="Costo unitario" value={asset.unit_cost} min={0} onChange={(v) => update({ unit_cost: v })} />
                  </div>
                  <button type="button" className="btn-ghost" onClick={() => set({ assets: plan.assets.filter((_, j) => j !== i) })}>
                    Quitar
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      <Card
        className="mb-6"
        title="Personas"
        subtitle="Salario bruto mensual. El motor suma las cargas del empleador de cada país y lo lleva a doce meses."
        action={
          <button type="button" className="btn-secondary" disabled={plan.staff.length >= 50}
            onClick={() => set({ staff: [...plan.staff, { title: "", area: "production", headcount: 1, monthly_salary: 0 }] })}>
            Agregar cargo
          </button>
        }
      >
        {plan.staff.length === 0 && <p className="text-sm text-navy-500">Sin personal contratado.</p>}
        <div className="space-y-4">
          {plan.staff.map((role, i) => {
            const update = (changes: Partial<typeof role>) =>
              set({ staff: plan.staff.map((r, j) => (j === i ? { ...r, ...changes } : r)) });
            return (
              <div key={i} className="grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
                <div className="md:col-span-2">
                  <TextField label="Cargo" value={role.title} onChange={(v) => update({ title: v })} />
                </div>
                <div>
                  <label className="label">Área</label>
                  <select className="input" value={role.area} onChange={(e) => update({ area: e.target.value as Area })}>
                    {AREAS.map((a) => <option key={a.value} value={a.value}>{a.label}</option>)}
                  </select>
                </div>
                <NumberField label="Personas" value={role.headcount} min={0} onChange={(v) => update({ headcount: Math.round(v) })} />
                <div className="flex gap-2 items-end">
                  <div className="flex-1">
                    <NumberField label="Salario mensual" value={role.monthly_salary} min={0} onChange={(v) => update({ monthly_salary: v })} />
                  </div>
                  <button type="button" className="btn-ghost" onClick={() => set({ staff: plan.staff.filter((_, j) => j !== i) })}>
                    Quitar
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      <Card className="mb-6" title="Gastos y canales" subtitle="Montos mensuales del año 1; desde el año 2 el motor los ajusta por la inflación esperada de cada año.">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <NumberField label="Gastos de administración" value={plan.admin_monthly} min={0} onChange={(v) => set({ admin_monthly: v })} suffix="al mes" hint="Arriendo, servicios, contador, software." />
          <NumberField label="Otros gastos de venta" value={plan.sales_monthly} min={0} onChange={(v) => set({ sales_monthly: v })} suffix="al mes" />
          <NumberField label="Publicidad y comunicación" value={plan.marketing_monthly} min={0} onChange={(v) => set({ marketing_monthly: v })} suffix="al mes" />
          <NumberField label="Distribución y comisiones" value={plan.distribution_cost_pct} min={0} max={99} step={0.5} onChange={(v) => set({ distribution_cost_pct: v })} suffix="% de ventas" hint="Domicilios, comisiones de plataformas y medios de pago." />
        </div>
      </Card>

      <Card
        className="mb-6"
        title="Cobros, pagos e inventario"
        subtitle="Definen el capital de trabajo: el dinero que queda atado entre que pagas y que cobras."
        action={
          <select
            className="input"
            defaultValue=""
            onChange={(e) => {
              const [customer, supplier, rotation] = e.target.value.split("|");
              if (!customer) return;
              const c = RELATION_PRESETS[customer], s = RELATION_PRESETS[supplier], r = ROTATION_PRESETS[rotation];
              set({
                credit_sales_pct: c.share * 100, receivable_days: [c.min_days, c.max_days],
                credit_purchases_pct: s.share * 100, payable_days: [s.min_days, s.max_days],
                inventory_days: [r.min_days, r.max_days],
              });
            }}
          >
            <option value="">Partir de un perfil del taller 2016…</option>
            <option value="communities|dedicated_personal|fairly_frequent">Comunidad de clientes, proveedor de trato personal</option>
            <option value="self_service|personal|very_frequent">Autoservicio, proveedor personal, rotación alta</option>
            <option value="personal|personal|infrequent">Clientes de trato personal, rotación baja</option>
          </select>
        }
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <NumberField label="Ventas a crédito" value={plan.credit_sales_pct} min={0} max={100} onChange={(v) => set({ credit_sales_pct: v })} suffix="% de ventas" />
          <RangeFields label="Días de cobro" value={plan.receivable_days} onChange={(v) => set({ receivable_days: v })} />
          <NumberField label="Compras a crédito" value={plan.credit_purchases_pct} min={0} max={100} onChange={(v) => set({ credit_purchases_pct: v })} suffix="% de compras" />
          <RangeFields label="Días de pago" value={plan.payable_days} onChange={(v) => set({ payable_days: v })} />
          <div />
          <RangeFields label="Días de inventario" value={plan.inventory_days} onChange={(v) => set({ inventory_days: v })} hint="Los perfiles del taller son supuestos de partida, no mediciones." />
        </div>
      </Card>

      <Card className="mb-6" title="Financiación" subtitle="Tasas efectivas anuales en la moneda local.">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <NumberField label="Deuda" value={plan.debt_pct} min={0} max={99} onChange={(v) => set({ debt_pct: v })} suffix="% de la inversión" />
          <NumberField label="Tasa del préstamo" value={plan.loan_rate_pct} min={0} step={0.5} onChange={(v) => set({ loan_rate_pct: v })} suffix="% e.a." />
          <NumberField label="Retorno que exiges como dueño" value={plan.required_return_pct} min={0} step={0.5} onChange={(v) => set({ required_return_pct: v })} suffix="% e.a." hint="El resultado lo compara con el de un inversionista diversificado." />
        </div>
      </Card>

      {problems.length > 0 && (
        <div className="card p-4 mb-6 border-amber-200 bg-amber-50/40">
          <p className="text-sm font-semibold text-amber-800 mb-2">Antes de calcular:</p>
          <ul className="text-sm text-amber-800 space-y-1">
            {problems.map((p) => <li key={p}>— {p}</li>)}
          </ul>
        </div>
      )}

      <WizardFooter onBack={goBack} onNext={goNext} />
    </div>
  );
}
