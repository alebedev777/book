import type { BookSource } from "./orderForm";
import type { Step } from "./wizard";
import type { Panel } from "./WizardChrome";

export function wizardGoNext(input: {
  panel: Panel | null;
  addingHero: boolean;
  loading: boolean;
  canAdvance: boolean;
  step: Step;
  hasStore: boolean;
  selectedCharacter: { id: string } | null;
  showCreateForm: boolean;
  choices: BookSource[];
  flow: Step[];
  finishProfile: () => void;
  finishPeople: (empty: boolean) => void;
  peopleCount: number;
  startBook: (choice: BookSource, fromPhoto?: boolean) => void;
  setStep: (step: Step) => void;
  setJourney: (flow: Step[]) => void;
  actionsGoNext: () => void;
}) {
  if ((input.panel && !input.addingHero) || input.loading || !input.canAdvance) return;
  if (input.step === "hero" && input.hasStore && input.selectedCharacter && !input.showCreateForm) {
    if (input.choices.length === 1) input.startBook(input.choices[0]);
    else input.setStep("shop");
    return;
  }
  if (input.step === "hero") input.setJourney(input.flow);
  if (input.step === "child_profile") input.finishProfile();
  else if (input.step === "near_people") input.finishPeople(input.peopleCount === 0);
  else input.actionsGoNext();
}

export function wizardGoBack(input: {
  loading: boolean;
  panel: Panel | null;
  addingHero: boolean;
  step: Step;
  plan: "single" | "subscription" | null;
  hasStore: boolean;
  setStep: (step: Step) => void;
  setPlan: (plan: "single" | "subscription" | null) => void;
  setBookProduct: (product: "single") => void;
  setPanel: (panel: Panel | null) => void;
  setError: (error: string | null) => void;
  contextBack: (step: "child_profile" | "near_people") => void;
  actionsGoBack: () => void;
}) {
  if (input.loading) return;
  if (input.panel === "subscription") {
    if (input.addingHero && input.step === "photo") input.setStep("hero");
    else if (input.plan) input.setPlan(null);
    else input.setPanel("profile");
    input.setError(null);
    return;
  }
  if (input.step === "shop" && input.plan) {
    const was = input.plan;
    input.setPlan(null);
    if (was === "subscription") input.setBookProduct("single");
  }
  else if (input.step === "shop" || (input.step === "door" && input.hasStore)) input.setStep("hero");
  else if (input.step === "child_profile" || input.step === "near_people") input.contextBack(input.step);
  else input.actionsGoBack();
}
