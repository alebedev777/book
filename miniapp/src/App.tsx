import { useLayoutEffect } from "react";
import { Arrival } from "./ui/Arrival";
import { DeleteSheet } from "./ui/DeleteSheet";
import { ErrorBoundary } from "./ui/ErrorBoundary";
import { SuggestionThanks } from "./ui/ThanksScreen";
import { useBookWizard, type BookWizard } from "./wizard/useBookWizard";
import { WizardStage } from "./wizard/WizardStage";
import { WizardDock, WizardHeader } from "./ui/WizardChrome";

export function App() {
  const wizard = useBookWizard();
  const { chrome, session, hero, shop, context } = wizard;
  const screenKey = chrome.panel === "subscription"
    ? `subscription:${chrome.addingHero ? chrome.step : shop.plan ?? "plans"}`
    : chrome.panel ?? (chrome.step === "shop" ? `shop:${shop.plan ?? "plans"}`
    : chrome.step === "near_people"
    ? `near_people:${context.childContext.personEditor === "new" ? "new" : context.childContext.personEditor?.id ?? "list"}`
    : chrome.step === "hero" ? `hero:${hero.editor?.id ?? (hero.creating ? "new" : "list")}` : chrome.step);

  useLayoutEffect(() => {
    if (chrome.stageRef.current) chrome.stageRef.current.scrollTop = 0;
  }, [screenKey, chrome.stageRef]);

  if ((!chrome.profileReady || !session.me) && chrome.profileError) {
    return <div className="app profile-retry">
      <p role="alert">{chrome.profileError}</p>
      <button className="primary" onClick={chrome.retryProfile}>Повторить загрузку</button>
    </div>;
  }
  if (!chrome.profileReady || !session.me) {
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
        inert={chrome.suggestionThanks ? true : undefined}
        aria-hidden={chrome.suggestionThanks || undefined}
      >
        {chrome.panel !== "suggest" && (
          <WizardHeader
            title={chrome.copy.title}
            lede={chrome.copy.lede}
            stepNumber={chrome.stepNumber}
            stepCount={chrome.stepCount}
          />
        )}
        <main ref={chrome.stageRef} className={stageClass(wizard)}>
          <div className="step-pane" key={chrome.panel ?? screenKey}>
            <ErrorBoundary
              key={chrome.panel ?? screenKey}
              fallback={<p className="error" role="alert">Не удалось показать этот экран. <button className="text-link" type="button" onClick={() => location.reload()}>Обновить</button></p>}
            >
              <WizardStage wizard={wizard} />
            </ErrorBoundary>
          </div>
        </main>
        {chrome.error && <p className="error banner">{chrome.error}</p>}
        <WizardDock
          addingHero={chrome.addingHero}
          editing={hero.editor !== null}
          editingProfile={chrome.step === "child_profile" && context.childContext.editingProfile}
          loading={chrome.loading}
          step={chrome.step}
          showBack={chrome.showBack}
          canSave={chrome.canSave}
          canAdvance={chrome.canAdvance}
          creditsLeft={chrome.creditsLeft}
          freeBook={chrome.source === "free"}
          onCancel={chrome.closeEditor}
          onSave={() => void chrome.saveEdit()}
          onBack={chrome.goBack}
          onNext={chrome.goNext}
          panel={chrome.panel}
          clientName={chrome.clientName}
          clientPhoto={chrome.clientPhoto}
          editingPerson={Boolean(context.childContext.personEditor)}
          onOpenPanel={chrome.openPanel}
          onOpenFlow={chrome.showFlow}
          showMenu
        />
        <DeleteSheet
          character={hero.deleting}
          loading={chrome.loading}
          onKeep={() => hero.onAskDelete(null)}
          onDelete={hero.removeHero}
        />
      </div>
      <SuggestionThanks open={chrome.suggestionThanks} />
    </div>
  );
}

function stageClass(wizard: BookWizard) {
  if (wizard.chrome.panelWait) return "stage waiting";
  if (wizard.chrome.panel === "suggest") return "stage suggest-stage";
  return "stage";
}
