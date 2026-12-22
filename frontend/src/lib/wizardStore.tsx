/**
 * Wizard state — a single Context that holds the BusinessModel under
 * construction as the entrepreneur walks through the steps.
 *
 * Mirrors the dataclasses in src/core/canvas/model.py:
 *   CustomerSegment, ValueProposition, Channel, RevenueStream,
 *   KeyResource/Activity/Partner, FitScore.
 * The canvas lists hold words; every number lives in `plan`.
 *
 * Each step mutates a slice; downstream steps can read whatever they need.
 */

import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
  type Dispatch,
  type ReactNode,
} from "react";

import { EMPTY_PLAN, type CountryCode, type PlanAnswers } from "./plan";
import { usableSeason } from "./seasonality";

// ---------- TYPES (mirror Python dataclasses) ----------

export type JobType = "functional" | "social" | "emotional";
export type GainType = "required" | "expected" | "desired" | "unexpected";
export type SegmentType =
  | "mass_market"
  | "niche"
  | "segmented"
  | "diversified"
  | "multi_sided";
export type ChannelType =
  | "awareness"
  | "evaluation"
  | "purchase"
  | "delivery"
  | "after_sales";
export type RevenueStreamType =
  | "one_time_sale"
  | "subscription"
  | "usage_fee"
  | "lending"
  | "licensing"
  | "advertising"
  | "marketplace_commission"
  | "leasing";
export type RelationshipType =
  | "personal_assistance"
  | "dedicated_personal_assistance"
  | "self_service"
  | "automated"
  | "community"
  | "co_creation";

export const RELATIONSHIP_LABELS: Record<RelationshipType, string> = {
  personal_assistance: "Asistencia personal",
  dedicated_personal_assistance: "Asistencia personal dedicada",
  self_service: "Autoservicio",
  automated: "Servicio automatizado",
  community: "Comunidad",
  co_creation: "Cocreación",
};
export type FitType =
  | "problem_solution"
  | "product_market"
  | "business_model";
export type ExperimentStage =
  | "discovery"
  | "validation"
  | "decide"
  | "scale";

export interface CustomerJob {
  description: string;
  job_type: JobType;
  importance: number; // 1-5
  satisfaction: number; // 1-5
}

export interface CustomerPain {
  description: string;
  severity: number; // 1-5
  frequency: number; // 1-5
}

export interface CustomerGain {
  description: string;
  relevance: number; // 1-5
  gain_type: GainType;
}

export interface CustomerSegment {
  // Stable identity of the segment in the wizard, so a rename can be told from a replacement.
  key: string;
  name: string;
  description: string;
  segment_type: SegmentType;
  jobs: CustomerJob[];
  pains: CustomerPain[];
  gains: CustomerGain[];
  // Customer relationships block: kept on the segment, so renaming it keeps them
  relationships: RelationshipType[];
}

export interface ValueProposition {
  headline: string;
  description: string;
  products_services: string[];
  pain_relievers: string[];
  gain_creators: string[];
  target_segment_names: string[];
  alternatives: string[];
}

export interface Channel {
  name: string;
  channel_type: ChannelType;
  description: string;
}

export interface RevenueStream {
  name: string;
  stream_type: RevenueStreamType;
  pricing_mechanism: string;
}

export interface KeyResource {
  name: string;
  resource_type: string;
  description: string;
}

export interface KeyActivity {
  name: string;
  description: string;
}

export interface KeyPartner {
  name: string;
  partner_type: string;
  description: string;
}

export interface FitScore {
  fit_type: FitType;
  score: number; // 0-100
  evidence_count: number;
  confidence: "low" | "medium" | "high";
  notes: string[];
}

export interface BusinessModel {
  business_name: string;
  country: CountryCode;
  industry: string;
  customer_segments: CustomerSegment[];
  value_propositions: ValueProposition[];
  channels: Channel[];
  revenue_streams: RevenueStream[];
  key_resources: KeyResource[];
  key_activities: KeyActivity[];
  key_partners: KeyPartner[];
  experiments_run: string[];
  // wizard-managed fields
  horizon_years: number;
  // every number of the plan, asked in the step of its block (sent to POST /api/v1/canvas/plan)
  plan: PlanAnswers;
}

// ---------- DEFAULTS ----------

export const EMPTY_SEGMENT: CustomerSegment = {
  key: "",
  name: "",
  description: "",
  segment_type: "niche",
  jobs: [],
  pains: [],
  gains: [],
  relationships: [],
};

export const EMPTY_VALUE_PROP: ValueProposition = {
  headline: "",
  description: "",
  products_services: [],
  pain_relievers: [],
  gain_creators: [],
  target_segment_names: [],
  alternatives: [],
};

export const EMPTY_CHANNEL: Channel = {
  name: "",
  channel_type: "awareness",
  description: "",
};

export const EMPTY_REVENUE_STREAM: RevenueStream = {
  name: "",
  stream_type: "subscription",
  pricing_mechanism: "",
};

export const EMPTY_KEY_RESOURCE: KeyResource = {
  name: "",
  resource_type: "",
  description: "",
};

export const EMPTY_KEY_ACTIVITY: KeyActivity = {
  name: "",
  description: "",
};

export const EMPTY_KEY_PARTNER: KeyPartner = {
  name: "",
  partner_type: "",
  description: "",
};

export const INITIAL_BUSINESS_MODEL: BusinessModel = {
  business_name: "",
  country: "CO",
  industry: "",
  customer_segments: [],
  value_propositions: [],
  channels: [],
  revenue_streams: [],
  key_resources: [],
  key_activities: [],
  key_partners: [],
  experiments_run: [],
  horizon_years: 5,
  plan: EMPTY_PLAN,
};

// ---------- EXPERIMENT LIBRARY (subset; mirrors src/core/canvas/experiments.py) ----------

export interface ExperimentMeta {
  id: string;
  name: string;
  description: string;
  stage: ExperimentStage;
  fit_type: FitType;
  cost: "free" | "low" | "medium" | "high";
  duration_days: number;
  evidence_strength: number;
  page_reference: string;
}

export const EXPERIMENT_LIBRARY: ExperimentMeta[] = [
  {
    id: "S1-01",
    name: "Entrevistas con clientes",
    description:
      "De 10 a 20 entrevistas a fondo con personas de tu segmento. Pregunta por lo que intentan lograr, lo que les molesta y lo que esperan ganar, no por tu solución.",
    stage: "discovery",
    fit_type: "problem_solution",
    cost: "free",
    duration_days: 14,
    evidence_strength: 4,
    page_reference: "p.103",
  },
  {
    id: "S1-02",
    name: "Un día con el cliente",
    description:
      "Pasa un día con un cliente posible. Observa lo que hace de verdad, no lo que dice que hace.",
    stage: "discovery",
    fit_type: "problem_solution",
    cost: "free",
    duration_days: 3,
    evidence_strength: 5,
    page_reference: "p.115",
  },
  {
    id: "S1-03",
    name: "Encuesta de problema y solución",
    description:
      "Encuesta a 50-100 personas del segmento sobre cuánto les importa cada tarea y qué tan satisfechas están con lo que usan hoy. Calcula un puntaje de oportunidad.",
    stage: "discovery",
    fit_type: "problem_solution",
    cost: "low",
    duration_days: 14,
    evidence_strength: 4,
    page_reference: "p.107",
  },
  {
    id: "S2-01",
    name: "Página de prueba",
    description:
      "Una sola página que describe tu propuesta de valor. Llévale tráfico pagado (USD 200-500) y mide cuántos dejan sus datos.",
    stage: "validation",
    fit_type: "problem_solution",
    cost: "low",
    duration_days: 7,
    evidence_strength: 3,
    page_reference: "p.149",
  },
  {
    id: "S2-02",
    name: "Prueba A/B de video explicativo",
    description:
      "Dos videos de 60 segundos que describen la propuesta de valor, mostrados a tu segmento en una prueba A/B. Mide si se entiende y si les importa.",
    stage: "validation",
    fit_type: "problem_solution",
    cost: "medium",
    duration_days: 14,
    evidence_strength: 3,
    page_reference: "p.151",
  },
  {
    id: "S2-03",
    name: "Servicio a mano",
    description:
      "Entrega la propuesta de valor a mano a 5-10 clientes, sin tecnología. Mide la satisfacción y cuánto pagarían.",
    stage: "validation",
    fit_type: "product_market",
    cost: "medium",
    duration_days: 30,
    evidence_strength: 4,
    page_reference: "p.179",
  },
  {
    id: "S2-04",
    name: "Producto con una persona detrás",
    description:
      "Los clientes usan lo que parece un producto, pero una persona hace el trabajo por detrás. Prueba la cadena de valor completa.",
    stage: "validation",
    fit_type: "product_market",
    cost: "medium",
    duration_days: 30,
    evidence_strength: 4,
    page_reference: "p.183",
  },
  {
    id: "S2-05",
    name: "Producto de una sola función",
    description:
      "Construye la ÚNICA función que entrega la propuesta de valor. Mide activación, retención y comentarios de los usuarios.",
    stage: "validation",
    fit_type: "product_market",
    cost: "high",
    duration_days: 90,
    evidence_strength: 5,
    page_reference: "p.187",
  },
  {
    id: "S2-06",
    name: "Puerta falsa",
    description:
      "Agrega en un canal que ya tienes un botón o una función que promete el producto. Mide los clics y las señales de interés antes de construirlo.",
    stage: "validation",
    fit_type: "problem_solution",
    cost: "low",
    duration_days: 7,
    evidence_strength: 2,
    page_reference: "p.155",
  },
  {
    id: "S2-07",
    name: "Prueba de precios",
    description:
      "Prueba distintos precios con clientes del segmento usando un análisis de Van Westendorp o de Gabor-Granger.",
    stage: "validation",
    fit_type: "business_model",
    cost: "low",
    duration_days: 7,
    evidence_strength: 4,
    page_reference: "p.215",
  },
  {
    id: "S2-08",
    name: "Encuesta de disposición a pagar",
    description:
      "Usa el método de Van Westendorp para encontrar el rango de precio adecuado. Encuesta a más de 100 personas del segmento.",
    stage: "validation",
    fit_type: "business_model",
    cost: "low",
    duration_days: 14,
    evidence_strength: 4,
    page_reference: "p.217",
  },
  {
    id: "S2-09",
    name: "Análisis conjunto",
    description:
      "Mide cuánto valoran los clientes cada atributo del producto. Es el estudio de precios más riguroso; necesita más de 200 respuestas.",
    stage: "validation",
    fit_type: "business_model",
    cost: "medium",
    duration_days: 14,
    evidence_strength: 5,
    page_reference: "p.221",
  },
  {
    id: "S2-10",
    name: "Revisión de la estructura de costos",
    description:
      "Arma un modelo de costos detallado con proveedores y operaciones. Valida el margen por unidad con costos reales.",
    stage: "validation",
    fit_type: "business_model",
    cost: "free",
    duration_days: 7,
    evidence_strength: 3,
    page_reference: "p.225",
  },
  {
    id: "S3-01",
    name: "Decidir si pivotar o perseverar",
    description:
      "Después de 3 o más experimentos de validación, puntúa la evidencia de encaje. Si queda por debajo de 60/100 en los tres encajes, considera un cambio de rumbo.",
    stage: "decide",
    fit_type: "business_model",
    cost: "free",
    duration_days: 3,
    evidence_strength: 3,
    page_reference: "p.249",
  },
  {
    id: "S3-02",
    name: "Decidir si cerrar o escalar",
    description:
      "Si el encaje es fuerte en los tres, prepárate para crecer: modelo financiero, plan de salida al mercado y búsqueda de inversión.",
    stage: "decide",
    fit_type: "business_model",
    cost: "free",
    duration_days: 7,
    evidence_strength: 3,
    page_reference: "p.255",
  },
];

// ---------- REDUCER ----------

type Action =
  | { type: "RESET" }
  | { type: "LOAD"; payload: BusinessModel }
  | { type: "SET_IDENTITY"; payload: Pick<BusinessModel, "business_name" | "country" | "industry" | "horizon_years"> }
  | { type: "SET_CUSTOMER_SEGMENTS"; payload: CustomerSegment[] }
  | { type: "SET_VALUE_PROPOSITIONS"; payload: ValueProposition[] }
  | { type: "SET_CHANNELS"; payload: Channel[] }
  | { type: "SET_REVENUE_STREAMS"; payload: RevenueStream[] }
  | { type: "SET_KEY_RESOURCES"; payload: KeyResource[] }
  | { type: "SET_KEY_ACTIVITIES"; payload: KeyActivity[] }
  | { type: "SET_KEY_PARTNERS"; payload: KeyPartner[] }
  | { type: "SET_EXPERIMENTS"; payload: string[] }
  | { type: "SET_PLAN"; payload: PlanAnswers };

function reducer(state: BusinessModel, action: Action): BusinessModel {
  switch (action.type) {
    case "RESET":
      return INITIAL_BUSINESS_MODEL;
    case "LOAD":
      return action.payload;
    case "SET_IDENTITY":
      return { ...state, ...action.payload };
    case "SET_CUSTOMER_SEGMENTS":
      return { ...state, customer_segments: action.payload };
    case "SET_VALUE_PROPOSITIONS":
      return { ...state, value_propositions: action.payload };
    case "SET_CHANNELS":
      return { ...state, channels: action.payload };
    case "SET_REVENUE_STREAMS":
      return { ...state, revenue_streams: action.payload };
    case "SET_KEY_RESOURCES":
      return { ...state, key_resources: action.payload };
    case "SET_KEY_ACTIVITIES":
      return { ...state, key_activities: action.payload };
    case "SET_KEY_PARTNERS":
      return { ...state, key_partners: action.payload };
    case "SET_EXPERIMENTS":
      return { ...state, experiments_run: action.payload };
    case "SET_PLAN":
      return { ...state, plan: action.payload };
    default:
      return state;
  }
}

// ---------- CONTEXT ----------

interface WizardContextValue {
  state: BusinessModel;
  dispatch: Dispatch<Action>;
  // Whether this browser keeps the draft; "unavailable" when storage is missing or refuses writes.
  draft: "saved" | "unavailable";
}

const WizardContext = createContext<WizardContextValue | undefined>(undefined);

// The draft is kept in this browser's local storage, so a reload or a closed tab does not lose the
// answers already saved by the store. Storage can be missing or refuse writes (private windows, blocked
// site data, a full quota); the wizard then works without it and says so.
export const DRAFT_KEY = "latam-valuation-engine:draft:v1";
const COUNTRIES: CountryCode[] = ["CO", "MX", "AR", "CL", "PE", "BR"];
const MAX_TEXT_STORED = 500;

// Element templates for the lists of the model, by field name. A list of strings has "" as template.
const ELEMENT: Record<string, unknown> = {
  customer_segments: EMPTY_SEGMENT,
  jobs: { description: "", job_type: "functional", importance: 0, satisfaction: 0 },
  pains: { description: "", severity: 0, frequency: 0 },
  gains: { description: "", relevance: 0, gain_type: "expected" },
  relationships: "",
  value_propositions: EMPTY_VALUE_PROP,
  products_services: "",
  pain_relievers: "",
  gain_creators: "",
  target_segment_names: "",
  alternatives: "",
  channels: EMPTY_CHANNEL,
  revenue_streams: EMPTY_REVENUE_STREAM,
  key_resources: EMPTY_KEY_RESOURCE,
  key_activities: EMPTY_KEY_ACTIVITY,
  key_partners: EMPTY_KEY_PARTNER,
  experiments_run: "",
  assets: { name: "", asset_class: "machinery", area: "production", quantity: 0, unit_cost: 0 },
  staff: { title: "", area: "production", headcount: 0, monthly_salary: 0 },
};
// Fields whose value must be one of a closed list (the backend or the forms reject anything else).
const ALLOWED: Record<string, readonly unknown[]> = {
  country: COUNTRIES,
  relationships: Object.keys(RELATIONSHIP_LABELS),
  segment_type: ["mass_market", "niche", "segmented", "diversified", "multi_sided"],
  job_type: ["functional", "social", "emotional"],
  gain_type: ["required", "expected", "desired", "unexpected"],
  channel_type: ["awareness", "evaluation", "purchase", "delivery", "after_sales"],
  stream_type: ["one_time_sale", "subscription", "usage_fee", "lending", "licensing", "advertising", "marketplace_commission", "leasing"],
  asset_class: ["buildings", "machinery", "furniture", "vehicles", "computers"],
  area: ["production", "admin", "sales"],
};
const DAY_RANGES = new Set(["receivable_days", "payable_days", "inventory_days"]);

/** `value` shaped like `template`, field by field; whatever does not fit falls back to the template. */
function conform(value: unknown, template: unknown, name = ""): unknown {
  if (DAY_RANGES.has(name)) {
    const ok = Array.isArray(value) && value.length === 2 && value.every((d) => Number.isInteger(d));
    return ok ? value : template;
  }
  if (name === "seasonality") return usableSeason(value) ? value : template;
  if (Array.isArray(template)) {
    if (!Array.isArray(value)) return template;
    const element = ELEMENT[name];
    if (element === undefined) return template;
    const kept = value.filter((v) => (typeof element === "object" ? v !== null && typeof v === "object" && !Array.isArray(v) : typeof v === typeof element));
    const allowed = ALLOWED[name];
    return kept.map((v) => conform(v, element)).filter((v) => !allowed || allowed.includes(v));
  }
  if (template !== null && typeof template === "object") {
    const source = value !== null && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
    return Object.fromEntries(Object.entries(template).map(([k, t]) => [k, conform(source[k], t, k)]));
  }
  if (name === "first_year") return Number.isInteger(value) ? value : null;
  if (typeof template === "number") return typeof value === "number" && Number.isFinite(value) ? value : template;
  if (typeof template === "string") {
    if (typeof value !== "string") return template;
    const allowed = ALLOWED[name];
    if (allowed && !allowed.includes(value)) return template;
    return value.slice(0, MAX_TEXT_STORED);
  }
  return typeof value === typeof template ? value : template;
}

/** A stored draft, read field by field and list item by list item against this version's model. */
export function restoreDraft(raw: string | null): BusinessModel {
  if (!raw) return INITIAL_BUSINESS_MODEL;
  try {
    return conform(JSON.parse(raw), INITIAL_BUSINESS_MODEL) as BusinessModel;
  } catch {
    return INITIAL_BUSINESS_MODEL;
  }
}

export type DraftStatus = "saved" | "unavailable";

function readStoredDraft(): { model: BusinessModel; status: DraftStatus } {
  try {
    return { model: restoreDraft(window.localStorage.getItem(DRAFT_KEY)), status: "saved" };
  } catch {
    return { model: INITIAL_BUSINESS_MODEL, status: "unavailable" };
  }
}

function writeDraft(model: BusinessModel): DraftStatus {
  try {
    if (model === INITIAL_BUSINESS_MODEL) window.localStorage.removeItem(DRAFT_KEY);
    else window.localStorage.setItem(DRAFT_KEY, JSON.stringify(model));
    return "saved";
  } catch {
    return "unavailable";
  }
}

export function WizardProvider({ children }: { children: ReactNode }) {
  const [initial] = useState(readStoredDraft);
  const [state, dispatch] = useReducer(reducer, initial.model);
  const [draft, setDraft] = useState<DraftStatus>(initial.status);
  const latest = useRef(state);
  latest.current = state;

  // Writes wait for a pause in typing; leaving the page writes at once.
  useEffect(() => {
    if (state === INITIAL_BUSINESS_MODEL) {
      setDraft(writeDraft(state));
      return;
    }
    const timer = window.setTimeout(() => setDraft(writeDraft(state)), 300);
    return () => window.clearTimeout(timer);
  }, [state]);
  useEffect(() => {
    const flush = () => writeDraft(latest.current);
    // Another tab of the wizard saved or cleared the draft: follow it, so this tab does not write an older one back.
    const follow = (event: StorageEvent) => {
      if (event.key === DRAFT_KEY || event.key === null) dispatch({ type: "LOAD", payload: restoreDraft(event.newValue) });
    };
    window.addEventListener("pagehide", flush);
    window.addEventListener("storage", follow);
    return () => {
      window.removeEventListener("pagehide", flush);
      window.removeEventListener("storage", follow);
    };
  }, []);

  const value = useMemo<WizardContextValue>(() => ({ state, dispatch, draft }), [state, draft]);
  return (
    <WizardContext.Provider value={value}>{children}</WizardContext.Provider>
  );
}

export function useWizard(): WizardContextValue {
  const ctx = useContext(WizardContext);
  if (!ctx) throw new Error("useWizard must be used within a <WizardProvider>");
  return ctx;
}

// ---------- FIT SCORING (mirrors src/core/canvas/model.py) ----------

export function computeProblemSolutionFit(model: BusinessModel): FitScore {
  const notes: string[] = [];
  let evidence = 0;
  let score = 0;
  let total = 0;

  for (const seg of model.customer_segments) {
    for (const job of seg.jobs) {
      total += 1;
      if (job.importance > 0) {
        evidence += 1;
        score += job.importance / 5;
      }
      const opp = job.importance - job.satisfaction;
      if (opp >= 1.5) {
        notes.push(
          `Gran oportunidad: "${job.description}" (brecha de ${opp.toFixed(1)} entre importancia y satisfacción)`,
        );
      }
    }
    for (const pain of seg.pains) {
      total += 1;
      if (pain.severity >= 4 && pain.frequency >= 3) {
        evidence += 1;
        score += 0.8;
        notes.push(`Frustración fuerte: "${pain.description}"`);
      }
    }
    for (const gain of seg.gains) {
      total += 1;
      if (gain.relevance >= 4) {
        evidence += 1;
        score += 0.6;
      }
    }
  }

  if (total === 0) {
    return {
      fit_type: "problem_solution",
      score: 0,
      evidence_count: 0,
      confidence: "low",
      notes: ["Sin necesidades, frustraciones ni beneficios definidos."],
    };
  }

  const rawPct = (100 * score) / total;
  const confidence: FitScore["confidence"] =
    evidence >= 5 ? "high" : evidence >= 2 ? "medium" : "low";
  return {
    fit_type: "problem_solution",
    score: Math.round(rawPct * 10) / 10,
    evidence_count: evidence,
    confidence,
    notes,
  };
}

export function computeProductMarketFit(model: BusinessModel): FitScore {
  const notes: string[] = [];
  let score = 0;
  let total = 0;

  // PV addresses the pains/gains
  const painRelievers = new Set(
    model.value_propositions.flatMap((vp) => vp.pain_relievers),
  );
  const gainCreators = new Set(
    model.value_propositions.flatMap((vp) => vp.gain_creators),
  );

  let addressablePains = 0;
  let addressedPains = 0;
  for (const seg of model.customer_segments) {
    for (const pain of seg.pains) {
      addressablePains += 1;
      const matches = Array.from(painRelievers).some((rel) =>
        rel.toLowerCase().includes(pain.description.toLowerCase().slice(0, 10)),
      );
      if (matches || painRelievers.size > 0) addressedPains += 1;
    }
  }
  if (addressablePains > 0) {
    total += 1;
    score += Math.min(1, addressedPains / addressablePains);
    notes.push(
      `${addressedPains}/${addressablePains} frustraciones atendidas por tu propuesta.`,
    );
  }

  // Has at least 1 product/service
  total += 1;
  if (model.value_propositions.some((vp) => vp.products_services.length > 0)) {
    score += 1;
    notes.push("Productos o servicios definidos.");
  } else {
    notes.push("Sin productos/servicios definidos.");
  }

  // Has channels
  total += 1;
  if (model.channels.length >= 3) {
    score += 1;
    notes.push(`${model.channels.length} canales (3+ ideal).`);
  } else if (model.channels.length > 0) {
    score += 0.5;
    notes.push(`${model.channels.length} canales.`);
  } else {
    notes.push("Sin canales definidos.");
  }

  // Gain creators align with gains
  const addressableGains = model.customer_segments.flatMap((s) => s.gains).length;
  if (addressableGains > 0) {
    total += 1;
    score += Math.min(1, gainCreators.size / addressableGains);
  }

  const rawPct = (100 * score) / Math.max(1, total);
  const confidence: FitScore["confidence"] =
    score >= total * 0.7 ? "high" : score >= total * 0.4 ? "medium" : "low";
  return {
    fit_type: "product_market",
    score: Math.round(rawPct * 10) / 10,
    evidence_count: Math.floor(score),
    confidence,
    notes,
  };
}

/** The two fits that depend only on what the canvas says; the business-model fit comes from the engine. */
export function computeCanvasFitScores(model: BusinessModel): FitScore[] {
  return [computeProblemSolutionFit(model), computeProductMarketFit(model)];
}
