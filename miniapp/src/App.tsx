import { Arrival } from "./Arrival";
import { DeleteSheet } from "./DeleteSheet";
import { SuggestionThanks } from "./ThanksScreen";
import { useBookWizard, type BookWizard } from "./useBookWizard";
import { WizardStage } from "./WizardStage";
import { WizardDock, WizardHeader } from "./WizardChrome";

export function App() {
  const wizard = useBookWizard();

  if (!wizard.profileReady) {
    return (
      <div className="app arrival-app">
        <Arrival />
      </div>
    );
  }

  return (
    <div className={wizard.profileLoaded ? "app" : "app menu-pending"}>
      <div
        className="app-column"
        inert={wizard.suggestionThanks ? true : undefined}
        aria-hidden={wizard.suggestionThanks || undefined}
      >
        {wizard.panel !== "suggest" && (
          <WizardHeader
            title={wizard.copy.title}
            lede={wizard.copy.lede}
            stepNumber={wizard.stepNumber}
            stepCount={wizard.flow.length}
          />
        )}
        <main ref={wizard.stageRef} className={stageClass(wizard)}>
          <div className="step-pane">
            <WizardStage wizard={wizard} />
          </div>
        </main>
        {wizard.error && <p className="error banner">{wizard.error}</p>}
        <WizardDock
          editing={wizard.editor !== null}
          loading={wizard.loading}
          step={wizard.step}
          showBack={wizard.showBack}
          canSave={wizard.canSave}
          canAdvance={wizard.canAdvance}
          creditsLeft={wizard.creditsLeft}
          onCancel={wizard.closeEditor}
          onSave={() => void wizard.saveEdit()}
          onBack={wizard.goBack}
          onNext={wizard.goNext}
          panel={wizard.panel}
          clientName={wizard.clientName}
          clientPhoto={wizard.clientPhoto}
          showStepActions={wizard.step !== "wait" && !(wizard.step === "near_people" && (wizard.childContext.personEditor || !wizard.nearPeople.length))}
          onOpenPanel={wizard.openPanel}
          onOpenFlow={wizard.showFlow}
          showMenu={wizard.profileLoaded}
        />
        {wizard.deleting && (
          <DeleteSheet
            character={wizard.deleting}
            loading={wizard.loading}
            onKeep={() => wizard.onAskDelete(null)}
            onDelete={() => {
              if (wizard.deleting) void wizard.removeHero(wizard.deleting);
            }}
          />
        )}
      </div>
      <SuggestionThanks open={wizard.suggestionThanks} />
    </div>
  );
}

function stageClass(wizard: BookWizard) {
  if (wizard.panelWait) return "stage waiting";
  if (wizard.panel === "suggest") return "stage suggest-stage";
  return "stage";
}
