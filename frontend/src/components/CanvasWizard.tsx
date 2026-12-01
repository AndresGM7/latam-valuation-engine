/**
 * Main wizard orchestrator. Renders the Stepper and the step that the
 * current route names.
 *
 * The wizard lives inside <WizardProvider> (see App.tsx) so each step
 * can read/write the same BusinessModel via useWizard().
 */

import { useCallback } from "react";

import { Stepper } from "./Stepper";
import { WelcomeStep } from "./steps/WelcomeStep";
import { CustomerSegmentsStep } from "./steps/CustomerSegmentsStep";
import { ValuePropositionStep } from "./steps/ValuePropositionStep";
import { ChannelsStep } from "./steps/ChannelsStep";
import { RelationshipsStep } from "./steps/RelationshipsStep";
import { RevenueStreamsStep } from "./steps/RevenueStreamsStep";
import { KeyBlocksStep } from "./steps/KeyBlocksStep";
import { CostStructureStep } from "./steps/CostStructureStep";
import { ExperimentsStep } from "./steps/ExperimentsStep";
import { ReviewStep } from "./steps/ReviewStep";
import { WIZARD_STEPS } from "./Stepper";

interface StepProps {
  goNext: () => void;
  goBack?: () => void;
}

const STEP_COMPONENTS: Array<(p: StepProps) => React.JSX.Element> = [
  (p) => <WelcomeStep {...p} />,
  (p) => <CustomerSegmentsStep {...p} />,
  (p) => <ValuePropositionStep {...p} />,
  (p) => <ChannelsStep {...p} />,
  (p) => <RelationshipsStep {...p} />,
  (p) => <RevenueStreamsStep {...p} />,
  (p) => <KeyBlocksStep {...p} />,
  (p) => <CostStructureStep {...p} />,
  (p) => <ExperimentsStep {...p} />,
  (p) => <ReviewStep {...p} />,
];

interface CanvasWizardProps {
  // The step comes from the URL (App.tsx), so links, Back and Forward stay in sync.
  step: number;
  onStepChange: (step: number) => void;
}

export function CanvasWizard({ step, onStepChange }: CanvasWizardProps) {
  const current = Math.min(Math.max(step, 1), STEP_COMPONENTS.length);
  const goNext = useCallback(() => onStepChange(Math.min(current + 1, STEP_COMPONENTS.length)), [current, onStepChange]);
  const goBack = useCallback(() => onStepChange(Math.max(current - 1, 1)), [current, onStepChange]);

  const StepComponent = STEP_COMPONENTS[current - 1];

  return (
    <div>
      <div className="mb-8">
        <Stepper current={current} />
      </div>
      <div className="bg-white rounded-xl border border-navy-100 shadow-card p-6 md:p-10">
        <StepComponent goNext={goNext} goBack={current > 1 ? goBack : undefined} />
      </div>
      <div className="text-center text-xs text-navy-400 mt-6">
        latam-valuation-engine · CANVAS Wizard · paso {current}/{WIZARD_STEPS.length}
      </div>
    </div>
  );
}
