import { useLayoutEffect } from "react";
import { Arrival } from "./Arrival";
import { DeleteSheet } from "./DeleteSheet";
import { SuggestionThanks } from "./ThanksScreen";
import { useBookWizard, type BookWizard } from "./useBookWizard";
import { WizardStage } from "./WizardStage";
import { WizardDock, WizardHeader } from "./WizardChrome";

export function App() {
  const wizard = useBookWizard();
  const screenKey = wizard.panel === "subscription"
    ? `subscription:${wizard.addingHero ? wizard.step : wizard.plan ?? "plans"}`
    : wizard.panel ?? (wizard.step === "shop" ? `shop:${wizard.plan ?? "plans"}`
    : wizard.step === "near_people"
    ? `near_people:${wizard.childContext.personEditor === "new" ? "new" : wizard.childContext.personEditor?.id ?? "list"}`
    : wizard.step === "hero" ? `hero:${wizard.editor?.id ?? (wizard.creating ? "new" : "list")}` : wizard.step);

  useLayoutEffect(() => {
    if (wizard.stageRef.current) wizard.stageRef.current.scrollTop = 0;
  }, [screenKey, wizard.stageRef]);

  if ((!wizard.profileReady || !wizard.me) && wizard.profileError) {
    return <div className="app profile-retry">
      <p role="alert">{wizard.profileError}</p>
      <button className="primary" onClick={wizard.retryProfile}>Повторить загрузку</button>
    </div>;
  }
  if (!wizard.profileReady || !wizard.me) {
    return (
      <div className="app arrival-app">
        <Arrival />
      </div>
    );
  }

  return (
    <div className="app">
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
            stepCount={wizard.stepCount}
          />
        )}
        <main ref={wizard.stageRef} className={stageClass(wizard)}>
          <div className="step-pane" key={wizard.panel ?? screenKey}>
            <WizardStage wizard={wizard} />
          </div>
        </main>
        {wizard.error && <p className="error banner">{wizard.error}</p>}
        <WizardDock
          addingHero={wizard.addingHero}
          editing={wizard.editor !== null}
          editingProfile={wizard.step === "child_profile" && wizard.childContext.editingProfile}
          loading={wizard.loading}
          step={wizard.step}
          showBack={wizard.showBack}
          canSave={wizard.canSave}
          canAdvance={wizard.canAdvance}
          creditsLeft={wizard.creditsLeft}
          freeBook={wizard.source === "free"}
          onCancel={wizard.closeEditor}
          onSave={() => void wizard.saveEdit()}
          onBack={wizard.goBack}
          onNext={wizard.goNext}
          panel={wizard.panel}
          clientName={wizard.clientName}
          clientPhoto={wizard.clientPhoto}
          editingPerson={Boolean(wizard.childContext.personEditor)}
          onOpenPanel={wizard.openPanel}
          onOpenFlow={wizard.showFlow}
          showMenu
        />
        <DeleteSheet
          character={wizard.deleting}
          loading={wizard.loading}
          onKeep={() => wizard.onAskDelete(null)}
          onDelete={wizard.removeHero}
        />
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
