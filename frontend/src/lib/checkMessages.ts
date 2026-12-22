/**
 * The engine's checks in Spanish. The engine writes each message in English
 * and sends its figures in `values` (src/core/canvas/analysis.py, Check);
 * these templates rebuild the message from those figures. A code without a
 * template keeps the engine's English text.
 *
 * Rates and shares in `values` are ratios (0.05 = 5 %).
 */

import type { PlanCheck } from "../api/client";
import { count, formatNumber, money } from "./format";

type Values = Record<string, number | string>;
interface Context {
  level: PlanCheck["level"];
  currency: string;
  country: string;
}

const COUNTRY_NAMES: Record<string, string> = {
  AR: "Argentina",
  BR: "Brasil",
  CL: "Chile",
  CO: "Colombia",
  MX: "México",
  PE: "Perú",
};

const n = (x: number | string | undefined) => Number(x);
const pct = (x: number | string | undefined, digits = 1) => `${formatNumber(n(x) * 100, digits)} %`;
// Always two decimals, as the engine prints it (1,00, not 1).
const beta = (x: number | string | undefined) => n(x).toFixed(2).replace(".", ",");

export const CHECK_MESSAGES: Record<string, (v: Values, c: Context) => string> = {
  salary_below_minimum_wage: (v, c) =>
    `Estos cargos ganan menos que el salario mínimo mensual de ${money(n(v.minimum_wage))} ${c.currency}: ${v.roles}. ` +
    "Salvo que sean de medio tiempo, la nómina está subestimada.",
  inflation_assumed_vs_latest: (v, c) =>
    `Precios y costos se ajustan con una inflación de ${
      n(v.constant) ? `${pct(v.first_rate)} al año` : `${pct(v.first_rate)} en ${v.first_year} y ${pct(v.last_rate)} en ${v.last_year}`
    }. La inflación de los últimos doce meses en ${c.country} es ${pct(v.latest)}.`,
  first_year_assumed: (v, c) => {
    const follows =
      n(v.follows_inflation) && n(v.follows_tax)
        ? "La inflación esperada y las tasas de impuesto legisladas siguen"
        : n(v.follows_inflation)
          ? "La inflación esperada sigue"
          : "Las tasas de impuesto legisladas siguen";
    return (
      `No se indicó el año calendario del año 1, así que se toma ${v.first_year}, el año siguiente a la revisión ` +
      `de los datos de ${c.country} (${v.reviewed}). ${follows} ese calendario; elige el año en el paso 8 si el plan empieza otro año.`
    );
  },
  required_return_vs_market: (v, c) =>
    `El retorno que exiges como dueño (${pct(v.required_return)}) está ${
      c.level === "notice" ? "por debajo del" : "en o por encima del"
    } costo del capital propio de un inversionista diversificado en ${c.country} (${pct(v.market_return)} en ${c.currency}, ${
      v.industry
        ? `con la beta desapalancada de ${beta(v.unlevered_beta)} de «${v.industry}»`
        : `con una beta desapalancada de ${beta(v.unlevered_beta)} porque no se eligió industria`
    } y una inflación esperada promedio de ${pct(v.average_inflation)}). Un dueño con su patrimonio concentrado en el negocio suele exigir más.`,
  loan_rate_vs_published_rate: (v, c) =>
    `La tasa del préstamo (${pct(v.loan_rate)}) está ${
      c.level === "notice" ? "por debajo de" : "en o por encima de"
    } la referencia publicada para crédito a pequeñas empresas (${pct(v.reference_rate)}).`,
  value_mostly_after_the_horizon: (v) =>
    `El ${pct(v.share, 0)} del valor presente de los flujos que entran viene de los años posteriores al año ${v.horizon_years}. ` +
    "El resultado depende sobre todo de que el negocio siga operando, y creciendo con los precios, cuando el plan termina.",
  no_margin_per_unit: () => "El costo variable más la distribución se llevan todo el precio: cada unidad vendida pierde dinero.",
  break_even_above_ceiling: (v) =>
    `Cubrir los costos fijos del año 1 exige ${count(n(v.break_even_units))} unidades, más que las ${count(n(v.ceiling_units))} ` +
    "que el negocio puede vender con su techo de penetración y su capacidad.",
  break_even: (v) =>
    `Cubrir los costos fijos del año 1 exige ${count(n(v.break_even_units))} unidades; el caso central vende ` +
    `${count(n(v.units_year1))} en el año 1 (${formatNumber(n(v.units_per_day), 1)} por día en ${v.days_in_year} días).`,
  capacity_not_stated: () =>
    "No se indicó capacidad, así que el plan supone que el personal y los activos listados alcanzan para entregar todo lo que se demanda.",
  capacity_binds: (v) => `En el caso central la demanda llega a la capacidad indicada de ${count(n(v.capacity))} unidades al año.`,
  survival_of_new_firms: (v, c) =>
    `En ${c.country}, el ${pct(v.surviving_share, 0)} de las empresas nuevas sigue operando después de ${v.age_years} años. ` +
    `Si el flujo de cada año se pondera por la parte de empresas que siguen vivas, el valor presente neto es ` +
    `${money(n(v.survival_weighted_npv))} ${c.currency}, frente a ${money(n(v.net_present_value))} si el plan se cumple.`,
  operating_margin_vs_listed_companies: (v) =>
    `El margen operativo del año ${v.horizon_years} es ${pct(v.plan_margin)}. Las ${v.firms} empresas listadas de «${v.industry}» ` +
    `en mercados emergentes ganan ${pct(v.listed_margin)} en conjunto. No son pequeñas empresas, pero un margen varias veces ` +
    "el suyo necesita una razón que el plan pueda nombrar.",
  first_year_sales_vs_comparable_businesses: (v) =>
    `Los ingresos del año 1 en el caso central son ${formatNumber(n(v.ratio), 1)} veces la referencia de «${v.sector}» ` +
    `(${money(n(v.reference_value))} ${String(v.reference_unit).replace("/year", " al año")}).`,
};

/** The check's message in Spanish, or the engine's English one when there is no template. */
export function checkMessage(check: PlanCheck, currency: string, countryCode: string): string {
  const template = CHECK_MESSAGES[check.code];
  if (!template) return check.message;
  return template(check.values ?? {}, { level: check.level, currency, country: COUNTRY_NAMES[countryCode] ?? countryCode });
}
