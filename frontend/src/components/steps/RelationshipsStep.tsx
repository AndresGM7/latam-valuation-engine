/**
 * Step 5 — Customer relationships.
 *
 * For each segment, the kinds of relationship the business keeps with it.
 * Each kind proposes the collection terms of the 2016 workshop; the terms
 * themselves are the plan's (state.plan), one set for all sales.
 */

import { RELATIONSHIP_PRESET } from "../../lib/plan";
import { RELATIONSHIP_LABELS, useWizard, type RelationshipType } from "../../lib/wizardStore";
import { CollectionCard } from "../planFields";
import { Card, StepHeader, WizardFooter } from "../ui";
import type { StepProps } from "./WelcomeStep";

const TYPES = Object.keys(RELATIONSHIP_LABELS) as RelationshipType[];

export function RelationshipsStep({ goNext, goBack }: StepProps) {
  const { state, dispatch } = useWizard();
  const segments = state.customer_segments;
  // Saved on every click, so leaving the step by any link or the browser keeps the choice.
  const toggle = (index: number, type: RelationshipType) =>
    dispatch({
      type: "SET_CUSTOMER_SEGMENTS",
      payload: segments.map((s, i) => {
        if (i !== index) return s;
        const current = s.relationships ?? [];
        return { ...s, relationships: current.includes(type) ? current.filter((t) => t !== type) : [...current, type] };
      }),
    });

  const selected = [...new Set(segments.flatMap((s) => s.relationships ?? []))];
  const presets = [...new Set(selected.map((t) => RELATIONSHIP_PRESET[t]).filter((p): p is string => p !== null))];

  return (
    <div>
      <StepHeader
        step={5}
        total={11}
        title="Relación con clientes"
        subtitle="Cómo atiendes a cada segmento. El tipo de relación sugiere cuánto vendes a crédito y en cuántos días cobras."
      />

      <Card className="mb-6" title="Tipo de relación por segmento">
        {segments.length === 0 && <p className="text-sm text-navy-500">Primero describe al menos un segmento en el paso 2.</p>}
        <div className="space-y-5">
          {segments.map((segment, index) => (
            <fieldset key={index}>
              <legend className="text-sm font-semibold text-navy-800 mb-2">{segment.name || `Segmento ${index + 1}`}</legend>
              <div className="flex flex-wrap gap-x-5 gap-y-2">
                {TYPES.map((type) => (
                  <label key={type} className="flex items-center gap-2 text-sm text-navy-700">
                    <input type="checkbox" checked={(segment.relationships ?? []).includes(type)} onChange={() => toggle(index, type)} />
                    {RELATIONSHIP_LABELS[type]}
                  </label>
                ))}
              </div>
            </fieldset>
          ))}
        </div>
        {selected.includes("co_creation") && (
          <p className="mt-4 text-xs text-navy-500">El taller 2016 no trae un perfil de cobro para la cocreación: escribe o revisa tus términos abajo.</p>
        )}
      </Card>

      <CollectionCard presets={presets} />

      <WizardFooter onBack={goBack} onNext={goNext} />
    </div>
  );
}
