/**
 * The business-model fit is computed by the engine from the plan
 * (metrics.business_model_fit, src/core/canvas/analysis.py); this file only
 * names its parts. The other two fits depend on the canvas alone
 * (computeCanvasFitScores in ./wizardStore).
 */

import type { BusinessModelFit } from "../api/client";

export const BUSINESS_FIT_PARTS: Record<Exclude<keyof BusinessModelFit, "score">, string> = {
  contribution_margin: "Margen de contribución: puntaje completo cuando queda al menos el 50 % del precio",
  fixed_cost_coverage: "Ventas del año 1 frente a las unidades que cubren los costos fijos (0 sin costos fijos)",
};

export interface ScoreTile {
  fit_type: "problem_solution" | "product_market" | "business_model";
  score: number;
}
