import type { BookWizard } from "./useBookWizard";
import { WizardFlow } from "./WizardFlow";
import { WizardPanels } from "./WizardPanels";

export function WizardStage({ wizard }: { wizard: BookWizard }) {
  return (
    <>
      <WizardPanels wizard={wizard} />
      <WizardFlow wizard={wizard} />
    </>
  );
}
