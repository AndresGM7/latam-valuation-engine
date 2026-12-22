/**
 * Main wizard orchestrator. Renders the Stepper and the step that the
 * current route names.
 *
 * The wizard lives inside <WizardProvider> (see App.tsx) so each step
 * can read/write the same BusinessModel via useWizard().
 */

import { useCallback } from "react";

import { CanvasMap, Stepper } from "./Stepper";
import { LivePreviewProvider } from "../lib/livePreview";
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
    <LivePreviewProvider>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[230px_minmax(0,1fr)] lg:gap-14">
        <aside className="hidden lg:sticky lg:top-6 lg:block lg:self-start">
          <Stepper current={current} />
        </aside>
        <div className="min-w-0">
          <CanvasMap current={current} className="mb-12" />
          <div key={current} className="step-enter">
            <StepComponent goNext={goNext} goBack={current > 1 ? goBack : undefined} />
          </div>
        </div>
      </div>
    </LivePreviewProvider>
  );
}
