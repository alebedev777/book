import { packTitle } from "../shop/BookPacks";
import { useEffect, useState } from "react";
import { fetchMe, getOrder, type Order } from "../api/api";
import { useOwnTalk } from "./ownTalk";
import type { BookSource } from "../api/orderForm";
import { screenCopy } from "./screenCopy";
import { useBookSession } from "./useBookSession";
import { useEnterAdvance } from "./useEnterAdvance";
import { wizardActions } from "./wizardActions";
import { contextOf } from "./childContext";
import { useChildContext } from "./useChildContext";
import { validAge, validName } from "./heroValidation";
import { useHeroDraft } from "./useHeroDraft";
import { useOrderWatch } from "./useOrderWatch";
import { useShopPanels } from "./useShopPanels";
import { useStoryDraft } from "./useStoryDraft";
import { canMove, storySelection } from "./wizardView";
import { bookChoices, bookFlow, coverPortraitUrl, latestReadyLook, OWN_DOOR, progressSteps, type Scene, type Step } from "./wizard";
import { wizardGoBack, wizardGoNext } from "./wizardNav";
import type { BookWizard } from "./wizardTypes";

export function useBookWizard(): BookWizard {
  const hero = useHeroDraft();
  const session = useBookSession();
  const [source, setSource] = useState<BookSource>("single");
  const ownTalk = useOwnTalk(source);
  const story = useStoryDraft(session.styles[0]?.id ?? null, ownTalk.reset);
  const { initData, telegramUser, me, setMe } = session;

  const [requestId, setRequestId] = useState(() => crypto.randomUUID());
  const [editConsent, setEditConsent] = useState(false);
  const [step, setStep] = useState<Step>("hero");
  const [journey, setJourney] = useState<Step[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [order, setOrder] = useState<Order | null>(null);
  const loaded = me !== null;
  const shop = useShopPanels({
    initData,
    loaded,
    refreshBooks: session.refreshBooks,
    setMe,
    books: session.books,
    booksError: session.booksError,
    referrals: session.referrals,
  });
  const {
    panel, setPanel, bookProduct, setBookProduct, plan, setPlan,
    shopRequested, setShopRequested, scheduleDrafts, setScheduleDrafts,
    panelWait, setPanelWait, suggestion, setSuggestion, pickedBooks, setPickedBooks,
    voicePack, setVoicePack, printing, setPrinting, suggestionThanks,
  } = shop;
  const { refreshBooks } = session;
  const printBook = session.books?.find(book => book.id === printing);

  const looksPending = me?.characters.some((character) => character.looks.some((look) => look.status === "pending"));
  useOrderWatch(order, setOrder, initData, Boolean(looksPending), setMe);

  const { characterId, creating, setCharacterId, setChildName, setChildAge, setCreating } = hero;

  useEffect(() => {
    if (!me || characterId) return;
    if (creating) return;
    for (const character of me.characters) {
      const look = latestReadyLook(character);
      if (!look) continue;
      setCharacterId(character.id);
      story.setStyleId(look.style_id);
      setChildName(character.name);
      setChildAge(character.age ? String(character.age) : "");
      return;
    }
    const draft = me.characters.find((character) => character.looks.length === 0) ?? me.characters[0];
    if (draft) {
      setCharacterId(draft.id);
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
    setChildName,
    setChildAge,
    setCreating,
    story.setStyleId,
  ]);

  const directOwn = story.doorId === OWN_DOOR;
  const sectionOwn = story.classId === OWN_DOOR;
  const own = directOwn || sectionOwn;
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
  const addingHero = panel === "subscription" && !!plan && !hasSaved;
  const showCreateForm = hero.creating || !hasSaved;
  const selectedCharacter = savedCharacters.find((item) => item.id === hero.characterId) ?? null;
  const context = contextOf(selectedCharacter);
  const inlineDetail = sectionOwn || Boolean((facts.door ?? session.doors[0])?.classes.every((item) => item.detail_optional));
  const ownTheme = sectionOwn && facts.door ? `${facts.door.title_ru}\n\n${story.problem.trim()}` : story.ownTheme;
  const conflict = facts.storyClass?.conflicts?.find((value) => context.profile.avoid.includes(value));
  const plannedFlow = bookFlow(showCreateForm, directOwn,
    showCreateForm || context.profile_status === "unseen",
    showCreateForm || context.people_status === "unseen", inlineDetail);
  // Saved statuses affect the next book, not the route already being followed.
  const flow = step === "hero" || !journey ? plannedFlow : bookFlow(
    journey.includes("photo"), directOwn, journey.includes("child_profile"), journey.includes("near_people"), inlineDetail);
  const childContext = useChildContext({ character: selectedCharacter, initData, loading, setLoading, setError, setMe, setStep, flow });
  const portraitUrl = source === "free" ? selectedCharacter?.photo_url ?? null
    : selectedCharacter?.looks.find(l => l.style_id === story.styleId)?.image_url
    ?? coverPortraitUrl(selectedCharacter, hero.photoUrl, hero.creating);
  const paymentsOn = me?.payments_enabled ?? false;
  const creditsLeft = !me?.store || (source === "free" ? Boolean(me.gift_available) : source === "balance"
    ? me.books_balance > 0 : me.store.singles.includes(characterId ?? ""));
  useEffect(() => {
    if (shopRequested && me?.store && selectedCharacter && !hero.editor && step === "hero") {
      setShopRequested(false);
      setStep("shop");
    }
  }, [shopRequested, me?.store, selectedCharacter, hero.editor, step]);
  const updateStore = (store: NonNullable<NonNullable<typeof me>["store"]>) =>
    setMe(current => current ? { ...current, store } : current);
  const canAdvance = step === "child_profile" || (step === "near_people" && !childContext.personEditor) || canMove({
    step,
    canHeroNext: showCreateForm ? validName(hero.childName) && validAge(hero.childAge) : hero.characterId !== null,
    canPhotoNext: Boolean(hero.photo || (!hero.creating && !hero.photoRemoved && selectedCharacter?.photo_url)) && hero.consent,
    canDoorNext: story.doorId !== null,
    canClassNext: sectionOwn ? story.problem.trim().length >= 2 : facts.canClassNext && !conflict,
    canDetailNext: story.problem.trim().length >= 2,
    canOwnNext: ownTalk.canNext,
    canStyleNext: story.styleId !== null,
    creditsLeft,
  });

  function startBook(choice: BookSource, fromPhoto = false) {
    setSource(choice);
    const setup = choice === "single";
    setJourney(bookFlow(fromPhoto, directOwn, false, setup, inlineDetail));
    setStep(setup ? "near_people" : "door");
  }

  async function reviewFailedOrder() {
    if (loading || order?.status !== "failed") return;
    setLoading(true);
    setError(null);
    try {
      const current = await getOrder(order.id, initData);
      if (current.status !== "failed") {
        setOrder(current);
        return;
      }
      const profile = await fetchMe(initData);
      setMe(profile);
      if (!profile.characters.some(child => child.id === characterId)) {
        setError("Герой больше недоступен. Выберите другого героя.");
        return;
      }
      // A confirmed failure needs a new key. Ambiguous POST failures keep their original key.
      setRequestId(crypto.randomUUID());
      setOrder(null);
      setStep("confirm");
    } catch {
      setError("Не удалось проверить заказ и баланс. Повторите проверку.");
    } finally {
      setLoading(false);
    }
  }

  const actions = wizardActions({
    onFirstMini: () => shopRequested || addingHero ? setStep("hero") : startBook("free", true),
    source, requestId,
    hero,
    story,
    talk: ownTalk,
    initData,
    me,
    setError,
    setLoading,
    setMe,
    setStep,
    setOrder,
    step,
    flow,
    hasSaved,
    own,
    ownTheme,
    facts,
    panel,
    setPanel,
    setPanelWait,
    booksReady: session.books !== null || !!session.booksError,
    referralsReady: session.referrals !== null,
  });
  function goNext() {
    wizardGoNext({
      panel, addingHero, loading, canAdvance, step,
      hasStore: Boolean(me?.store),
      selectedCharacter, showCreateForm,
      choices: me && selectedCharacter ? bookChoices(me, selectedCharacter.id) : [],
      flow,
      finishProfile: () => childContext.finishProfile(),
      finishPeople: (empty) => childContext.finishPeople(empty),
      peopleCount: context.people.length,
      startBook, setStep, setJourney,
      advanceStory: actions.advanceStory,
    });
  }
  function goBack() {
    wizardGoBack({
      loading, panel, addingHero, step, plan,
      hasStore: Boolean(me?.store),
      editor: hero.editor,
      creating: hero.creating,
      hasSaved,
      closeEditor: actions.closeEditor,
      cancelCreate: actions.cancelCreate,
      setStep, setPlan, setBookProduct: () => setBookProduct("single"), setPanel, setError,
      contextBack: (current) => childContext.back(current),
      flow,
    });
  }
  useEnterAdvance(goNext, hero.editor !== null);

  const picking = step === "hero" && !hero.creating && hasSaved;
  const copy = screenCopy({
    panel: addingHero ? null : panel,
    step,
    picking,
    orderStatus: order?.status,
    factStands: Boolean(facts.storyClass?.fact_stands),
    referralBonus: session.referrals?.bonus_books,
    printBook: Boolean(printBook),
    hasStore: Boolean(me?.store),
    plan,
    bookProduct,
    packTitle: packTitle(bookProduct),
    addingHero,
    editor: Boolean(hero.editor),
    classFactHint: facts.storyClass?.hint,
    classFactLine: facts.storyClass?.line,
    doorTitle: facts.door?.title_ru,
    childName: hero.childName,
  });
  const steps = progressSteps(flow, journey, {
    store: Boolean(me?.store),
    showCreateForm,
    hasSaved,
    giftAvailable: Boolean(me?.gift_available),
  });
  const stepIndex = steps.indexOf(step);
  const stepNumber = !panel && stepIndex >= 0 ? stepIndex + 1 : null;

  return {
    chrome: {
      profileReady: session.profileReady,
      profileError: session.profileError,
      retryProfile: session.retryProfile,
      panel,
      panelWait,
      addingHero,
      step,
      flow,
      stepNumber: picking || hero.editor || childContext.editing ? null : stepNumber,
      stepCount: steps.length,
      copy,
      error,
      loading,
      order,
      suggestionThanks: suggestionThanks.open,
      stageRef: suggestionThanks.stageRef,
      clientName: me?.user.first_name || telegramUser?.first_name || "Вы",
      clientPhoto: me?.user.photo_url || telegramUser?.photo_url || null,
      showBack: step !== "wait" && (step !== "hero" || (hero.creating && hasSaved)),
      canAdvance,
      canSave: (!hero.editPhoto || editConsent) && validName(hero.editName) && validAge(hero.editAge),
      creditsLeft,
      source,
      paymentsOn,
      offlineCatalog: session.offlineCatalog,
      goNext,
      goBack,
      openPanel: actions.openPanel,
      showFlow: () => {
        setPanelWait(null);
        setPlan(null);
        if (step === "shop") setStep("hero");
        if (panel !== null) setPanel(null);
      },
      closeEditor: actions.closeEditor,
      saveEdit: actions.saveEdit,
    },
    session: {
      initData,
      me,
      doors: session.doors,
      styles: session.styles,
      books: session.books,
      booksError: session.booksError,
      referrals: session.referrals,
      refreshMe: () => fetchMe(initData).then(setMe).catch(() => undefined),
      refreshBooks,
      updateStore,
    },
    hero: {
      creating: hero.creating,
      hasSaved,
      editor: hero.editor,
      savedCharacters,
      selectedCharacter,
      characterId: hero.characterId,
      childName: hero.childName,
      childAge: hero.childAge,
      editName: hero.editName,
      editAge: hero.editAge,
      editPhotoUrl: hero.editPhotoUrl,
      photoUrl: hero.photoUrl || (!hero.creating && !hero.photoRemoved
        ? coverPortraitUrl(selectedCharacter, null, false)
        : null),
      consent: hero.consent,
      editConsent,
      setEditConsent,
      deleting,
      onAskDelete: hero.setPendingDelete,
      removeHero: actions.removeHero,
      onChildName: hero.setChildName,
      onChildAge: hero.setChildAge,
      onEditName: hero.setEditName,
      onEditAge: hero.setEditAge,
      onEditPhoto: (file: File | null) => { setEditConsent(false); hero.setEditPhoto(file); },
      onChooseLook: actions.chooseLook,
      onChooseDraft: actions.chooseDraft,
      onBeginEdit: (character: NonNullable<typeof selectedCharacter>) => {
        if (step === "shop") {
          setShopRequested(true);
          setStep("hero");
        }
        actions.beginEdit(character);
      },
      onStartCreate: actions.startCreate,
      onPhoto: (file: File | null) => {
        hero.setPhoto(file);
        hero.setPhotoRemoved(file === null);
      },
      onConsent: hero.setConsent,
    },
    story: {
      doorId: story.doorId,
      door: facts.door,
      classId: story.classId,
      conflict,
      storyClass: facts.storyClass,
      whoId: story.whoId,
      whoCustom: story.whoCustom,
      sceneId: story.sceneId,
      sceneCustom: story.sceneCustom,
      talk: ownTalk,
      problem: story.problem,
      register: story.register,
      styleId: story.styleId,
      classTitle: facts.classTitle,
      portraitUrl,
      whoTitle: facts.whoTitle,
      sceneTitle: facts.sceneTitle,
      styleTitle: facts.styleTitle,
      registerLabel: facts.registerLabel,
      ownTheme,
      own,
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
      onStyle: story.setStyleId,
      onAnother: () => { setRequestId(crypto.randomUUID()); actions.startAnother(); },
      reviewFailedOrder,
    },
    shop: {
      plan,
      setPlan,
      bookProduct,
      setBookProduct,
      scheduleDrafts,
      setScheduleDrafts,
      startBook,
      openPaidBook: (child: NonNullable<typeof selectedCharacter>) => {
        actions.chooseDraft(child);
        setPanel(null);
        setPlan(null);
        setShopRequested(false);
        setRequestId(crypto.randomUUID());
        startBook("single");
      },
      openPlans: () => { setPlan(null); actions.openPanel("subscription"); },
    },
    library: {
      pickedBooks,
      setPickedBooks,
      voicePack,
      setVoicePack,
      printBook,
      setPrinting,
    },
    context: {
      childContext,
      nearPeople: context.people,
      onEditContext: (character: typeof selectedCharacter, next: "child_profile" | "near_people") => {
        if (!character) return;
        if (character.id !== hero.characterId) {
          const look = latestReadyLook(character);
          if (look) actions.chooseLook(character, look.style_id);
          else actions.chooseDraft(character);
        }
        childContext.open(next, step === "door" || step === "shop" ? step : "hero");
      },
    },
    panels: {
      suggestion,
      setSuggestion,
      onSuggest: () => setPanel("suggest"),
      onSuggestBack: () => setPanel("profile"),
      onSuggestionSent: suggestionThanks.show,
    },
  };
}

export type { BookWizard, LibraryWizard, ShopWizard } from "./wizardTypes";

