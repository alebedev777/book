import { startTransition, useEffect, useState } from "react";
import { type Order } from "./api";
import { useOwnTalk } from "./ownTalk";
import { screenCopy } from "./screenCopy";
import { useBookSession } from "./useBookSession";
import { useEnterAdvance } from "./useEnterAdvance";
import { wizardActions } from "./wizardActions";
import { useHeroDraft } from "./useHeroDraft";
import { useOrderWatch } from "./useOrderWatch";
import { useStoryDraft } from "./useStoryDraft";
import { canMove, storySelection } from "./wizardView";
import { bookFlow, coverPortraitUrl, latestReadyLook, OWN_DOOR, type Scene, type Step } from "./wizard";
import type { Panel } from "./WizardChrome";

const SUGGESTION_THANKS_MS = 4000;

export function useBookWizard() {
  const hero = useHeroDraft();
  const session = useBookSession(hero.askCreate);
  const ownTalk = useOwnTalk();
  const story = useStoryDraft(session.styles[0]?.id ?? null, ownTalk.reset);
  const { initData, telegramUser, me, setMe } = session;

  const [step, setStep] = useState<Step>("hero");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [order, setOrder] = useState<Order | null>(null);
  const [panel, setPanel] = useState<Panel | null>(null);
  const [panelWait, setPanelWait] = useState<Panel | null>(null);
  const [suggestionThanks, setSuggestionThanks] = useState(false);

  const looksPending = me?.characters.some((character) => character.looks.some((look) => look.status === "pending"));
  useOrderWatch(order, setOrder, initData, Boolean(looksPending), setMe);

  const { characterId, creating, setCharacterId, setPickedStyleId, setChildName, setChildAge, setCreating } = hero;

  useEffect(() => {
    if (!me || characterId || creating) return;
    for (const character of me.characters) {
      const look = latestReadyLook(character);
      if (!look) continue;
      setCharacterId(character.id);
      setPickedStyleId(look.style_id);
      story.setStyleId(look.style_id);
      setChildName(character.name);
      setChildAge(character.age ? String(character.age) : "");
      return;
    }
    const draft = me.characters.find((character) => character.looks.length === 0);
    if (draft) {
      setCharacterId(draft.id);
      setPickedStyleId(null);
      setChildName(draft.name);
      setChildAge(draft.age ? String(draft.age) : "");
      return;
    }
    if (me.characters.length === 0) setCreating(true);
  }, [
    me,
    characterId,
    creating,
    setCharacterId,
    setPickedStyleId,
    setChildName,
    setChildAge,
    setCreating,
    story.setStyleId,
  ]);

  const own = story.doorId === OWN_DOOR;
  const facts = storySelection({
    doors: session.doors,
    styles: session.styles,
    doorId: story.doorId,
    classId: story.classId,
    whoId: story.whoId,
    whoCustom: story.whoCustom,
    sceneId: story.sceneId,
    sceneCustom: story.sceneCustom,
    styleId: story.styleId,
    own,
    register: story.register,
  });
  const savedCharacters = me?.characters ?? [];
  const deleting = savedCharacters.find((item) => item.id === hero.pendingDelete) ?? null;
  const hasSaved = savedCharacters.length > 0;
  const showCreateForm = hero.creating || !hasSaved;
  const flow = bookFlow(showCreateForm, own);
  const selectedCharacter = savedCharacters.find((item) => item.id === hero.characterId) ?? null;
  const portraitUrl = coverPortraitUrl(selectedCharacter, hero.photoUrl, hero.creating);
  const paymentsOn = me?.payments_enabled ?? false;
  const creditsLeft = !paymentsOn || (me?.books_balance ?? 0) > 0;
  const canAdvance = canMove({
    step,
    canHeroNext: showCreateForm ? hero.childName.trim().length >= 2 : hero.characterId !== null,
    canPhotoNext: hero.photo !== null && hero.consent,
    canDoorNext: story.doorId !== null,
    canClassNext: facts.canClassNext,
    canOwnNext: ownTalk.canNext,
    canStyleNext: story.styleId !== null,
    creditsLeft,
  });

  const actions = wizardActions({
    hero,
    story,
    talk: ownTalk,
    initData,
    telegramUser,
    setError,
    setLoading,
    setMe,
    setStep,
    setOrder,
    step,
    flow,
    hasSaved,
    own,
    canAdvance,
    facts,
    panel,
    setPanel,
    setPanelWait,
    booksReady: session.books !== null,
    referralsReady: session.referrals !== null,
  });
  useEnterAdvance(actions.goNext, hero.editor !== null);

  useEffect(() => {
    if (!suggestionThanks) return;
    const timer = window.setTimeout(() => {
      const stage = document.querySelector(".stage");
      if (stage instanceof HTMLElement) stage.scrollTop = 0;
      startTransition(() => {
        setSuggestionThanks(false);
        setPanel("profile");
      });
    }, SUGGESTION_THANKS_MS);
    return () => window.clearTimeout(timer);
  }, [suggestionThanks]);

  useEffect(() => {
    if (!panelWait) return;
    const ready = panelWait === "referrals" ? session.referrals !== null : session.books !== null;
    if (!ready) return;
    setPanel(panelWait);
    setPanelWait(null);
  }, [panelWait, session.books, session.referrals]);

  const picking = step === "hero" && !hero.creating && hasSaved;
  const copy = screenCopy({
    panel,
    step,
    picking,
    orderDone: order?.status === "done",
    factStands: Boolean(facts.storyClass?.fact_stands),
  });
  const stepNumber = !panel && step !== "wait" && flow.indexOf(step) >= 0 ? flow.indexOf(step) + 1 : null;

  return {
    profileReady: session.profileReady,
    profileLoaded: session.profileLoaded,
    panel,
    panelWait,
    suggestionThanks,
    step,
    flow,
    stepNumber,
    copy,
    error,
    loading,
    order,
    initData,
    books: session.books,
    booksError: session.booksError,
    referrals: session.referrals,
    me,
    doors: session.doors,
    styles: session.styles,
    doorId: story.doorId,
    door: facts.door,
    classId: story.classId,
    whoId: story.whoId,
    whoCustom: story.whoCustom,
    sceneId: story.sceneId,
    sceneCustom: story.sceneCustom,
    talk: ownTalk,
    problem: story.problem,
    register: story.register,
    creating: hero.creating,
    hasSaved,
    editor: hero.editor,
    savedCharacters,
    characterId: hero.characterId,
    pickedStyleId: hero.pickedStyleId,
    childName: hero.childName,
    childAge: hero.childAge,
    editName: hero.editName,
    editAge: hero.editAge,
    editPhoto: hero.editPhoto,
    editPhotoUrl: hero.editPhotoUrl,
    photoUrl: hero.photoUrl,
    consent: hero.consent,
    styleId: story.styleId,
    classTitle: facts.classTitle,
    portraitUrl,
    whoTitle: facts.whoTitle,
    sceneTitle: facts.sceneTitle,
    styleTitle: facts.styleTitle,
    registerLabel: facts.registerLabel,
    ownTheme: story.ownTheme,
    own,
    creditsLeft,
    paymentsOn,
    offlineCatalog: session.offlineCatalog,
    deleting,
    canAdvance,
    canSave: hero.editName.trim().length >= 2,
    showBack: step !== "wait" && (step !== "hero" || (hero.creating && hasSaved)),
    clientName: me?.user.first_name || telegramUser?.first_name || "Вы",
    clientPhoto: me?.user.photo_url || telegramUser?.photo_url || null,
    onChooseDoor: story.chooseDoor,
    onChooseClass: story.chooseClass,
    onWho: (id: string) => {
      story.setWhoId(id);
      story.setWhoCustom("");
    },
    onWhoCustom: (value: string) => {
      story.setWhoCustom(value);
      if (value.trim()) story.setWhoId(null);
    },
    onScene: (id: Scene) => {
      story.setSceneId(id);
      story.setSceneCustom("");
    },
    onSceneCustom: (value: string) => {
      story.setSceneCustom(value);
      if (value.trim()) story.setSceneId(null);
    },
    onProblem: story.setProblem,
    onRegister: story.setRegister,
    onChildName: hero.setChildName,
    onChildAge: hero.setChildAge,
    onEditName: hero.setEditName,
    onEditAge: hero.setEditAge,
    onEditPhoto: hero.setEditPhoto,
    onChooseLook: actions.chooseLook,
    onChooseDraft: actions.chooseDraft,
    onBeginEdit: actions.beginEdit,
    onAskDelete: hero.setPendingDelete,
    removeHero: actions.removeHero,
    onStartCreate: actions.startCreate,
    onPhoto: hero.setPhoto,
    onConsent: hero.setConsent,
    onStyle: story.setStyleId,
    onSuggest: () => setPanel("suggest"),
    onSuggestBack: () => setPanel("profile"),
    onSuggestionSent: () => {
      const active = document.activeElement;
      if (active instanceof HTMLElement) active.blur();
      startTransition(() => setSuggestionThanks(true));
    },
    onAnother: actions.startAnother,
    closeEditor: actions.closeEditor,
    saveEdit: actions.saveEdit,
    goBack: actions.goBack,
    goNext: actions.goNext,
    openPanel: actions.openPanel,
    showFlow: () => {
      setPanelWait(null);
      if (panel !== null) setPanel(null);
    },
  };
}

export type BookWizard = ReturnType<typeof useBookWizard>;
