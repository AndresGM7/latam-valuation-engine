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
  useMemo,
  useReducer,
  type Dispatch,
  type ReactNode,
} from "react";

import { EMPTY_PLAN, type CountryCode, type PlanAnswers } from "./plan";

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
  resource_type: "physical",
  description: "",
};

export const EMPTY_KEY_ACTIVITY: KeyActivity = {
  name: "",
  description: "",
};

export const EMPTY_KEY_PARTNER: KeyPartner = {
  name: "",
  partner_type: "supplier",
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
    name: "Customer interviews",
    description:
      "10-20 in-depth interviews with people in your target segment. Focus on jobs, pains, gains — not your solution.",
    stage: "discovery",
    fit_type: "problem_solution",
    cost: "free",
    duration_days: 14,
    evidence_strength: 4,
    page_reference: "p.103",
  },
  {
    id: "S1-02",
    name: "Day-in-the-life shadowing",
    description:
      "Spend a day with a potential customer. Observe what they actually do, not what they say they do.",
    stage: "discovery",
    fit_type: "problem_solution",
    cost: "free",
    duration_days: 3,
    evidence_strength: 5,
    page_reference: "p.115",
  },
  {
    id: "S1-03",
    name: "Problem-solution fit survey",
    description:
      "Survey 50-100 segment members on importance of jobs and satisfaction with current solutions. Calculate opportunity scores.",
    stage: "discovery",
    fit_type: "problem_solution",
    cost: "low",
    duration_days: 14,
    evidence_strength: 4,
    page_reference: "p.107",
  },
  {
    id: "S2-01",
    name: "Landing page smoke test",
    description:
      "Single page describing your value proposition. Drive paid traffic (USD 200-500). Measure sign-up conversion.",
    stage: "validation",
    fit_type: "problem_solution",
    cost: "low",
    duration_days: 7,
    evidence_strength: 3,
    page_reference: "p.149",
  },
  {
    id: "S2-02",
    name: "Explainer video A/B test",
    description:
      "Two 60-second videos describing the value proposition. A/B test with target segment. Measure comprehension + relevance.",
    stage: "validation",
    fit_type: "problem_solution",
    cost: "medium",
    duration_days: 14,
    evidence_strength: 3,
    page_reference: "p.151",
  },
  {
    id: "S2-03",
    name: "Concierge MVP",
    description:
      "Manually deliver the value proposition to 5-10 customers. No tech. Measure satisfaction and willingness to pay.",
    stage: "validation",
    fit_type: "product_market",
    cost: "medium",
    duration_days: 30,
    evidence_strength: 4,
    page_reference: "p.179",
  },
  {
    id: "S2-04",
    name: "Wizard of Oz MVP",
    description:
      "Customers interact with what looks like a product; a human behind the scenes does the work. Tests the full value chain.",
    stage: "validation",
    fit_type: "product_market",
    cost: "medium",
    duration_days: 30,
    evidence_strength: 4,
    page_reference: "p.183",
  },
  {
    id: "S2-05",
    name: "Single-feature MVP",
    description:
      "Build the ONE feature that delivers the value proposition. Measure activation, retention, qualitative feedback.",
    stage: "validation",
    fit_type: "product_market",
    cost: "high",
    duration_days: 90,
    evidence_strength: 5,
    page_reference: "p.187",
  },
  {
    id: "S2-06",
    name: "Fake-door test",
    description:
      "Add a button/feature to an existing channel that promises the product. Measure click-through and intent signals before building.",
    stage: "validation",
    fit_type: "problem_solution",
    cost: "low",
    duration_days: 7,
    evidence_strength: 2,
    page_reference: "p.155",
  },
  {
    id: "S2-07",
    name: "Pricing page test",
    description:
      "Test different price points with target customers using a Van Westendorp or Gabor-Granger analysis.",
    stage: "validation",
    fit_type: "business_model",
    cost: "low",
    duration_days: 7,
    evidence_strength: 4,
    page_reference: "p.215",
  },
  {
    id: "S2-08",
    name: "Willingness-to-pay survey",
    description:
      "Use Van Westendorp PSM to find the optimal price range. Survey 100+ people in segment.",
    stage: "validation",
    fit_type: "business_model",
    cost: "low",
    duration_days: 14,
    evidence_strength: 4,
    page_reference: "p.217",
  },
  {
    id: "S2-09",
    name: "Conjoint analysis",
    description:
      "Quantify how customers value different product attributes. Most rigorous pricing research; needs 200+ respondents.",
    stage: "validation",
    fit_type: "business_model",
    cost: "medium",
    duration_days: 14,
    evidence_strength: 5,
    page_reference: "p.221",
  },
  {
    id: "S2-10",
    name: "Cost structure walk-through",
    description:
      "Build a detailed cost model with suppliers and operations. Validate unit economics with real cost data.",
    stage: "validation",
    fit_type: "business_model",
    cost: "free",
    duration_days: 7,
    evidence_strength: 3,
    page_reference: "p.225",
  },
  {
    id: "S3-01",
    name: "Pivot or persevere decision",
    description:
      "After 3+ validation experiments, score fit evidence. If < 60/100 across all 3 fits, consider a pivot.",
    stage: "decide",
    fit_type: "business_model",
    cost: "free",
    duration_days: 3,
    evidence_strength: 3,
    page_reference: "p.249",
  },
  {
    id: "S3-02",
    name: "Kill or scale decision",
    description:
      "If strong fit across all 3, prepare for scale: financial model, go-to-market plan, fundraising.",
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
}

const WizardContext = createContext<WizardContextValue | undefined>(undefined);

export function WizardProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, INITIAL_BUSINESS_MODEL);
  const value = useMemo<WizardContextValue>(
    () => ({ state, dispatch }),
    [state],
  );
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
          `Gran oportunidad: "${job.description}" (opportunity=${opp.toFixed(1)})`,
        );
      }
    }
    for (const pain of seg.pains) {
      total += 1;
      if (pain.severity >= 4 && pain.frequency >= 3) {
        evidence += 1;
        score += 0.8;
        notes.push(`Pain extremo: "${pain.description}"`);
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
      notes: ["No jobs, pains, or gains defined."],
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
      `${addressedPains}/${addressablePains} pains addressed by pain relievers.`,
    );
  }

  // Has at least 1 product/service
  total += 1;
  if (model.value_propositions.some((vp) => vp.products_services.length > 0)) {
    score += 1;
    notes.push("Products/services definidos.");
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
