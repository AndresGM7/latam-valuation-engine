/**
 * The financial-plan questions, grouped by the canvas block that asks them
 * (docs/questionnaire.md, section 1). Every group reads and writes
 * state.plan, the only place the wizard keeps numbers.
 */

import { useQuery } from "@tanstack/react-query";

import { api } from "../api/client";
import { RELATION_PRESETS, ROTATION_PRESETS, type Area, type AssetClass, type PlanAnswers } from "../lib/plan";
import { MONTH_NAMES, SEASON_PRESETS, presetOf } from "../lib/seasonality";
import { useWizard } from "../lib/wizardStore";
import { Card, NumberField, TextField } from "./ui";

export function usePlan() {
  const { state, dispatch } = useWizard();
  const countries = useQuery({ queryKey: ["canvas-countries"], queryFn: api.listCountries, retry: 0 });
  const currency = countries.data?.find((c) => c.country === state.country)?.currency ?? "moneda local";
  const plan = state.plan;
  const set = (changes: Partial<PlanAnswers>) => dispatch({ type: "SET_PLAN", payload: { ...plan, ...changes } });
  return { plan, set, currency };
}

const ASSET_CLASSES: { value: AssetClass; label: string }[] = [
  { value: "machinery", label: "Maquinaria y equipo" },
  { value: "computers", label: "Computadores" },
  { value: "furniture", label: "Muebles y enseres" },
  { value: "vehicles", label: "Vehículos" },
  { value: "buildings", label: "Edificaciones" },
];

export const AREAS: { value: Area; label: string }[] = [
  { value: "production", label: "Producción" },
  { value: "admin", label: "Administración" },
  { value: "sales", label: "Ventas" },
];

export const PRESET_LABELS: Record<string, string> = {
  personal: "Asistencia personal",
  dedicated_personal: "Asistencia personal dedicada",
  self_service: "Autoservicio",
  automated: "Servicio automatizado",
  communities: "Comunidad",
};

const ROTATION_LABELS: Record<string, string> = {
  very_frequent: "Rotación muy frecuente",
  fairly_frequent: "Rotación frecuente",
  infrequent: "Rotación poco frecuente",
};

export function RangeFields({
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

const describe = (p: { min_days: number; max_days: number; share?: number }) =>
  `${p.share !== undefined ? `${Math.round(p.share * 100)} % a crédito, ` : ""}${p.min_days} a ${p.max_days} días`;

export function MarketSizeCard() {
  const { plan, set } = usePlan();
  return (
    <Card
      className="mb-6"
      title="Tamaño del mercado"
      subtitle="Cuántas personas o empresas hay en todos los segmentos que vas a atender, sin contar dos veces a quien está en más de uno. El plan proyecta un solo mercado con un solo precio."
    >
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <NumberField label="Tamaño del segmento" value={plan.segment_size} min={0} onChange={(v) => set({ segment_size: Math.round(v) })} suffix="personas o empresas" />
        <TextField label="Fuente del tamaño" value={plan.segment_source} onChange={(v) => set({ segment_source: v })} placeholder="Ej. DANE, proyección de población 2026" />
      </div>
    </Card>
  );
}

export function OfferCard() {
  const { plan, set, currency } = usePlan();
  return (
    <Card
      className="mb-6"
      title="Precio y costo de una unidad"
      subtitle={`Precio del año 1 sin impuestos a las ventas, en ${currency}. Un solo precio para todo lo que vendes: si tienes varios productos, usa el precio promedio de una venta.`}
    >
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <NumberField label="Precio por unidad" value={plan.price} min={0} onChange={(v) => set({ price: v })} suffix={currency} />
        <NumberField label="Incertidumbre del precio" value={plan.price_uncertainty_pct} min={0} max={99} onChange={(v) => set({ price_uncertainty_pct: v })} suffix="± %" />
        <NumberField label="Costo variable" value={plan.variable_cost_pct} min={0} max={100} step={0.5} onChange={(v) => set({ variable_cost_pct: v })} suffix="% del precio" hint="Lo que cuesta producir o comprar cada unidad: insumos, mercancía, empaque. Envíos, comisiones y medios de pago van en Canales." />
        <NumberField label="Compras por cliente al año" value={plan.purchases_per_customer_per_year} min={0} step={1} onChange={(v) => set({ purchases_per_customer_per_year: v })} />
      </div>
    </Card>
  );
}

export function ChannelCostCard() {
  const { plan, set } = usePlan();
  return (
    <Card className="mb-6" title="Costo de los canales" subtitle="Para todos los canales juntos. Montos mensuales del año 1.">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <NumberField label="Distribución y comisiones" value={plan.distribution_cost_pct} min={0} max={99} step={0.5} onChange={(v) => set({ distribution_cost_pct: v })} suffix="% de ventas" hint="Envíos, comisiones de plataformas y medios de pago." />
        <NumberField label="Publicidad y comunicación" value={plan.marketing_monthly} min={0} onChange={(v) => set({ marketing_monthly: v })} suffix="al mes" />
      </div>
    </Card>
  );
}

export function CollectionCard({ presets }: { presets: string[] }) {
  const { plan, set } = usePlan();
  return (
    <Card
      className="mb-6"
      title="Cómo te pagan los clientes"
      subtitle="Un solo conjunto de términos para todas las ventas: si tus segmentos pagan distinto, escribe un promedio. Cada perfil del taller 2016 reemplaza lo que haya; son supuestos de partida, no mediciones."
    >
      {presets.length > 0 && (
        <div className="flex flex-wrap gap-2 mb-4">
          {presets.map((key) => {
            const p = RELATION_PRESETS[key];
            return (
              <button
                key={key}
                type="button"
                className="btn-secondary text-xs"
                onClick={() => set({ credit_sales_pct: p.share * 100, receivable_days: [p.min_days, p.max_days] })}
              >
                Usar el perfil «{PRESET_LABELS[key]}» ({describe(p)})
              </button>
            );
          })}
        </div>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <NumberField label="Ventas a crédito" value={plan.credit_sales_pct} min={0} max={100} onChange={(v) => set({ credit_sales_pct: v })} suffix="% de ventas" />
        <RangeFields label="Días de cobro" value={plan.receivable_days} onChange={(v) => set({ receivable_days: v })} />
      </div>
    </Card>
  );
}

export function DemandCard() {
  const { plan, set } = usePlan();
  return (
    <Card
      className="mb-6"
      title="Cuánto del mercado ganas"
      subtitle="La penetración es la parte del mercado que te compra. Nadie publica cuánto mercado gana un negocio nuevo: es tu supuesto, y el resultado muestra cuánto depende de él."
    >
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <NumberField label="Penetración del año 1: mínima" value={plan.penetration_min_pct} min={0} max={100} step={0.1} onChange={(v) => set({ penetration_min_pct: v })} suffix="%" />
        <NumberField label="Penetración del año 1: máxima" value={plan.penetration_max_pct} min={0} max={100} step={0.1} onChange={(v) => set({ penetration_max_pct: v })} suffix="%" />
        <NumberField label="Techo de penetración" value={plan.penetration_ceiling_pct} min={0} max={100} step={0.1} onChange={(v) => set({ penetration_ceiling_pct: v })} suffix="%" hint="La parte del mercado que nunca superas en el horizonte." />
        <NumberField label="Crecimiento anual de clientes: mínimo" value={plan.growth_min_pct} min={-99} step={1} onChange={(v) => set({ growth_min_pct: v })} suffix="%" />
        <NumberField label="Crecimiento anual de clientes: más probable" value={plan.growth_mode_pct} min={-99} step={1} onChange={(v) => set({ growth_mode_pct: v })} suffix="%" />
        <NumberField label="Crecimiento anual de clientes: máximo" value={plan.growth_max_pct} min={-99} step={1} onChange={(v) => set({ growth_max_pct: v })} suffix="%" />
      </div>
      {plan.penetration_max_pct === 0 && (
        <p className="mt-4 text-xs text-amber-700">
          Con una penetración del año 1 de 0 % el plan no vende ese año. Sirve para un año de preparación; si no es lo que
          quieres, indica la parte del mercado que esperas ganar.
        </p>
      )}
    </Card>
  );
}

export function SeasonalityCard() {
  const { plan, set } = usePlan();
  const preset = presetOf(plan.seasonality);
  return (
    <Card
      className="mb-6"
      title="Cómo se reparten tus ventas en el año"
      subtitle="Reparte las ventas de cada año entre sus meses; no cambia el total del año. Sirve para ver en qué mes te falta más caja. Los puntos de partida son formas aproximadas, no mediciones: reemplázalas con las ventas por mes de tu negocio o de uno parecido."
    >
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
        <div>
          <label className="label" htmlFor="season-preset">Punto de partida</label>
          <select
            id="season-preset"
            className="input"
            value={preset?.id ?? "custom"}
            onChange={(e) => {
              const chosen = SEASON_PRESETS.find((p) => p.id === e.target.value);
              if (chosen) set({ seasonality: [...chosen.weights] });
            }}
          >
            {SEASON_PRESETS.map((p) => (
              <option key={p.id} value={p.id}>{p.label}</option>
            ))}
            {!preset && <option value="custom">Personalizada</option>}
          </select>
          <p className="mt-1 text-xs text-navy-500">{preset?.note ?? "Pesos que ajustaste tú."}</p>
        </div>
        <div>
          <label className="label" htmlFor="start-month">Mes en que empieza el año 1</label>
          <select id="start-month" className="input" value={plan.start_month} onChange={(e) => set({ start_month: Number(e.target.value) })}>
            {MONTH_NAMES.map((name, i) => (
              <option key={name} value={i + 1}>{name}</option>
            ))}
          </select>
          <p className="mt-1 text-xs text-navy-500">Ubica los meses fuertes dentro de tu año de operación.</p>
        </div>
      </div>
      <div className="grid grid-cols-3 gap-3 sm:grid-cols-4 md:grid-cols-6">
        {MONTH_NAMES.map((name, i) => (
          <NumberField
            key={name}
            label={name}
            value={plan.seasonality[i]}
            min={0}
            step={0.1}
            onChange={(v) => set({ seasonality: plan.seasonality.map((w, j) => (j === i ? v : w)) })}
          />
        ))}
      </div>
      <p className="mt-3 text-xs text-navy-500">
        Solo importa la proporción entre meses: 2 frente a 1 es el doble de ventas, antes del alza de precios dentro del año. Un mes en 0 no vende.
      </p>
    </Card>
  );
}

export function AssetsCard() {
  const { plan, set, currency } = usePlan();
  return (
    <Card
      className="mb-6"
      title="Activos que compras al empezar"
      subtitle={`En ${currency}. Se deprecian con la vida útil fiscal del país y se reponen al terminar.`}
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
            <div key={i} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
              <div className="md:col-span-2">
                <TextField label="Activo" value={asset.name} onChange={(v) => update({ name: v })} />
              </div>
              <div className="md:col-span-2">
                <label className="label">Clase</label>
                <select className="input" value={asset.asset_class} onChange={(e) => update({ asset_class: e.target.value as AssetClass })}>
                  {ASSET_CLASSES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="label">Área</label>
                <select className="input" value={asset.area} onChange={(e) => update({ area: e.target.value as Area })}>
                  {AREAS.map((a) => <option key={a.value} value={a.value}>{a.label}</option>)}
                </select>
              </div>
              <div className="md:col-span-2">
                <NumberField label="Cantidad" value={asset.quantity} min={0} onChange={(v) => update({ quantity: Math.round(v) })} />
              </div>
              <div className="md:col-span-4 flex gap-2 items-end">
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
  );
}

export function StaffCard() {
  const { plan, set, currency } = usePlan();
  return (
    <Card
      className="mb-6"
      title="Personas"
      subtitle={`Salario bruto mensual del año 1 en ${currency}. El motor suma los aportes y prestaciones del empleador de cada país y lo lleva a doce meses.`}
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
            <div key={i} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
              <div className="md:col-span-4">
                <TextField label="Cargo" value={role.title} onChange={(v) => update({ title: v })} />
              </div>
              <div className="md:col-span-2">
                <label className="label">Área</label>
                <select className="input" value={role.area} onChange={(e) => update({ area: e.target.value as Area })}>
                  {AREAS.map((a) => <option key={a.value} value={a.value}>{a.label}</option>)}
                </select>
              </div>
              <div className="md:col-span-2">
                <NumberField label="Personas" value={role.headcount} min={0} onChange={(v) => update({ headcount: Math.round(v) })} />
              </div>
              <div className="md:col-span-4 flex gap-2 items-end">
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
  );
}

export function ActivityCostCard() {
  const { plan, set } = usePlan();
  return (
    <Card className="mb-6" title="Capacidad y gastos de operar" subtitle="Montos mensuales del año 1; desde el año 2 el motor los ajusta por la inflación esperada de cada año.">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <NumberField label="Capacidad (opcional)" value={plan.capacity_units_per_year} min={0} onChange={(v) => set({ capacity_units_per_year: v })} suffix="unidades/año" hint="Lo máximo que puedes entregar. 0 = sin tope." />
        <NumberField label="Gastos de administración" value={plan.admin_monthly} min={0} onChange={(v) => set({ admin_monthly: v })} suffix="al mes" hint="Arriendo, servicios, contador, software y pagos fijos a socios." />
        <NumberField label="Otros gastos de venta" value={plan.sales_monthly} min={0} onChange={(v) => set({ sales_monthly: v })} suffix="al mes" />
      </div>
    </Card>
  );
}

export function PartnerTermsCard() {
  const { plan, set } = usePlan();
  return (
    <Card
      className="mb-6"
      title="Cómo les pagas a tus proveedores"
      subtitle="Lo que les compras ya está en el costo variable: aquí solo se pregunta cuándo pagas, para no contarlo dos veces. El plan no tiene una línea para pagos fijos a socios; súmalos en gastos de administración o en otros gastos de venta, según su naturaleza."
    >
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-4">
        <div>
          <label className="label">Perfil del proveedor (taller 2016)</label>
          <select
            className="input"
            value=""
            onChange={(e) => {
              const p = RELATION_PRESETS[e.target.value];
              if (p) set({ credit_purchases_pct: p.share * 100, payable_days: [p.min_days, p.max_days] });
            }}
          >
            <option value="">Elegir para completar compras a crédito y días de pago…</option>
            {Object.entries(RELATION_PRESETS).map(([key, p]) => (
              <option key={key} value={key}>{PRESET_LABELS[key]} ({describe(p)})</option>
            ))}
          </select>
        </div>
        <div>
          <label className="label">Rotación del inventario (taller 2016)</label>
          <select
            className="input"
            value=""
            onChange={(e) => {
              const r = ROTATION_PRESETS[e.target.value];
              if (r) set({ inventory_days: [r.min_days, r.max_days] });
            }}
          >
            <option value="">Elegir para completar los días de inventario…</option>
            {Object.entries(ROTATION_PRESETS).map(([key, r]) => (
              <option key={key} value={key}>{ROTATION_LABELS[key]} ({describe(r)})</option>
            ))}
          </select>
        </div>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <NumberField label="Compras a crédito" value={plan.credit_purchases_pct} min={0} max={100} onChange={(v) => set({ credit_purchases_pct: v })} suffix="% del costo variable" hint="El motor aplica este porcentaje a todo el costo variable." />
        <RangeFields label="Días de pago" value={plan.payable_days} onChange={(v) => set({ payable_days: v })} />
        <div className="hidden md:block" />
        <RangeFields label="Días de inventario" value={plan.inventory_days} onChange={(v) => set({ inventory_days: v })} hint="Cuántos días de costo variable tienes guardados en inventario." />
      </div>
    </Card>
  );
}
