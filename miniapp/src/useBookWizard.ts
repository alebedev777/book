import { packTitle, type BookProduct } from "./BookPacks";
import { useEffect, useState } from "react";
import { fetchMe, getOrder, type Order } from "./api";
import type { Period } from "./apiTypes";
import { useOwnTalk } from "./ownTalk";
import type { BookSource } from "./orderForm";
import { screenCopy } from "./screenCopy";
import { useBookSession } from "./useBookSession";
import { useEnterAdvance } from "./useEnterAdvance";
import { wizardActions } from "./wizardActions";
import { contextOf } from "./childContext";
import { useChildContext } from "./useChildContext";
import { validAge, validName } from "./heroValidation";
import { useHeroDraft } from "./useHeroDraft";
import { useOrderWatch } from "./useOrderWatch";
import { useStoryDraft } from "./useStoryDraft";
import { useSuggestionThanks } from "./useSuggestionThanks";
import { canMove, storySelection } from "./wizardView";
import { bookChoices, bookFlow, coverPortraitUrl, latestReadyLook, OWN_DOOR, type Scene, type Step } from "./wizard";
import type { Panel } from "./WizardChrome";

function sessionJson<T>(key: string, fallback: T): T {
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export function useBookWizard() {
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
  const [panel, setPanel] = useState<Panel | null>(() =>
    /[?&](print|video|books)=/.test(location.search) ? "books" : null);
  const [bookProduct, setBookProduct] = useState<BookProduct>("single");
  const [plan, setPlan] = useState<"single" | "subscription" | null>(null);
  const [shopRequested, setShopRequested] = useState(() => new URLSearchParams(location.search).has("shop"));
  const [scheduleDrafts, setScheduleDrafts] = useState<Record<string, Pick<Period, "style" | "clock" | "theme" | "send"> | undefined>>({});
  const { refreshBooks } = session;
  const loaded = me !== null;
  useEffect(() => {
    if (!initData || !panel || !loaded) return;
    let cancelled = false;
    const refresh = () => {
      void refreshBooks();
      void fetchMe(initData).then(v => { if (!cancelled) setMe(v); }).catch(() => undefined);
    };
    refresh();
    const timer = window.setInterval(refresh, 15000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [panel, initData, loaded, refreshBooks, setMe]);
  const [panelWait, setPanelWait] = useState<Panel | null>(null);
  const suggestionThanks = useSuggestionThanks(setPanel);
  const [suggestion, setSuggestion] = useState(() => sessionJson("miniapp-suggestion", ""));
  const [pickedBooks, setPickedBooks] = useState(() => {
    const fromUrl = new URLSearchParams(location.search).getAll("video");
    return fromUrl.length ? fromUrl : sessionJson<string[]>("miniapp-picked-books", []);
  });
  const [voicePack, setVoicePack] = useState(() => sessionJson("miniapp-voice-pack", 0));
  useEffect(() => {
    if (suggestion.trim()) sessionStorage.setItem("miniapp-suggestion", JSON.stringify(suggestion));
    else sessionStorage.removeItem("miniapp-suggestion");
  }, [suggestion]);
  useEffect(() => {
    sessionStorage.setItem("miniapp-picked-books", JSON.stringify(pickedBooks));
  }, [pickedBooks]);
  useEffect(() => {
    sessionStorage.setItem("miniapp-voice-pack", JSON.stringify(voicePack));
  }, [voicePack]);
  const [printing, setPrinting] = useState(() => new URLSearchParams(location.search).get("print"));
  const printBook = session.books?.find(book => book.id === printing);

  const looksPending = me?.characters.some((character) => character.looks.some((look) => look.status === "pending"));
  useOrderWatch(order, setOrder, initData, Boolean(looksPending), setMe);

  const { characterId, creating, setCharacterId, setChildName, setChildAge, setCreating } = hero;

  useEffect(() => {
    if (!me || characterId) return;
    if (creating && me.characters.length > 0) {
      setCreating(false);
      return;
    }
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
    setJourney(bookFlow(fromPhoto, directOwn, false, false, inlineDetail));
    setStep("door");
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
    canAdvance,
    ownTheme,
    facts,
    panel,
    setPanel,
    setPanelWait,
    booksReady: session.books !== null || !!session.booksError,
    referralsReady: session.referrals !== null,
  });
  function goNext() {
    if ((panel && !addingHero) || loading || !canAdvance) return;
    if (step === "hero" && me?.store && selectedCharacter && !showCreateForm) {
      const choices = bookChoices(me, selectedCharacter.id);
      if (choices.length === 1) startBook(choices[0]);
      else setStep("shop");
      return;
    }
    if (step === "hero") setJourney(flow);
    if (step === "child_profile") childContext.finishProfile();
    else if (step === "near_people") childContext.finishPeople(context.people.length === 0);
    else actions.goNext();
  }
  function goBack() {
    if (loading) return;
    if (panel === "subscription") {
      if (addingHero && step === "photo") setStep("hero");
      else if (plan) setPlan(null);
      else setPanel("profile");
      setError(null);
      return;
    }
    if (step === "shop" && plan) {
      const was = plan;
      setPlan(null);
      if (was === "subscription") setBookProduct("single");
    }
    else if (step === "shop" || (step === "door" && me?.store)) setStep("hero");
    else if (step === "child_profile" || step === "near_people") childContext.back(step);
    else actions.goBack();
  }
  useEnterAdvance(goNext, hero.editor !== null);

  useEffect(() => {
    if (!panelWait) return;
    const ready = panelWait === "referrals" ? session.referrals !== null : session.books !== null || !!session.booksError;
    if (!ready) return;
    setPanel(panelWait);
    setPanelWait(null);
  }, [panelWait, session.books, session.booksError, session.referrals]);

  const picking = step === "hero" && !hero.creating && hasSaved;
  const copy = screenCopy({
    panel: addingHero ? null : panel,
    step,
    picking,
    orderStatus: order?.status,
    factStands: Boolean(facts.storyClass?.fact_stands),
    referralBonus: session.referrals?.bonus_books,
  });
  // The topic, situation and parent's details are one stage, regardless of the path chosen.
  const steps: Step[] = [];
  if (!me?.store) steps.push(...flow);
  else {
    if (flow.includes("photo")) steps.push("hero", "photo");
    if (!showCreateForm || (!hasSaved && me.gift_available)) steps.push("door", "style", "confirm");
  }
  const inTopic = step === "class" || step === "own" || step === "detail";
  const stepIndex = steps.indexOf(me?.store && inTopic ? "door" : step);
  const stepNumber = !panel && stepIndex >= 0 ? stepIndex + 1 : null;

  return {
    refreshMe: () => { void fetchMe(initData).then(setMe).catch(() => undefined); },
    updateStore, selectedCharacter, source, editConsent, setEditConsent, refreshBooks, scheduleDrafts, setScheduleDrafts,
    startBook,
    plan, setPlan, addingHero, bookProduct, setBookProduct,
    openPlans: () => { setPlan(null); actions.openPanel("subscription"); },
    openPaidBook: (child: NonNullable<typeof selectedCharacter>) => {
      actions.chooseDraft(child);
      setPanel(null);
      setPlan(null);
      setShopRequested(false);
      setRequestId(crypto.randomUUID());
      startBook("single");
    },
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
    profileReady: session.profileReady,
    profileError: session.profileError,
    retryProfile: session.retryProfile,
    panel,
    panelWait,
    suggestion, setSuggestion,
    pickedBooks, setPickedBooks, voicePack, setVoicePack, printBook, setPrinting,
    suggestionThanks: suggestionThanks.open,
    stageRef: suggestionThanks.stageRef,
    step,
    flow,
    stepNumber: picking || hero.editor || childContext.editing ? null : stepNumber,
    stepCount: steps.length,
    copy: panel === "books" && printBook && me?.store
      ? { title: "Печать книги", lede: "Заполните заявку для расчёта стоимости." }
      : (panel === "subscription" || (!panel && step === "shop")) && plan && !addingHero
      ? { title: plan === "single" ? packTitle(bookProduct) : "Подписка на месяц", lede: "" }
      : !panel && hero.editor ? { title: "Изменить героя", lede: "Изменения попадут в следующие книги." }
      : !panel && step === "class" && facts.storyClass?.fact_stands ? { ...copy, title: facts.storyClass.hint, lede: facts.storyClass.line }
      : !panel && step === "class" && facts.door ? { ...copy, title: facts.door.title_ru }
      : !panel && step === "child_profile" ? { ...copy, title: `Ваш герой — ${hero.childName}` } : !panel && step === "near_people" ? { ...copy, title: "Рядом с ребёнком" } : copy,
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
    conflict,
    storyClass: facts.storyClass,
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
    childName: hero.childName,
    childAge: hero.childAge,
    editName: hero.editName,
    editAge: hero.editAge,
    editPhotoUrl: hero.editPhotoUrl,
    photoUrl: hero.photoUrl || (!hero.creating && !hero.photoRemoved ? selectedCharacter?.photo_url ?? null : null),
    consent: hero.consent,
    styleId: story.styleId,
    classTitle: facts.classTitle,
    portraitUrl,
    whoTitle: facts.whoTitle,
    sceneTitle: facts.sceneTitle,
    styleTitle: facts.styleTitle,
    registerLabel: facts.registerLabel,
    ownTheme,
    own,
    creditsLeft,
    paymentsOn,
    offlineCatalog: session.offlineCatalog,
    deleting,
    canAdvance,
    canSave: (!hero.editPhoto || editConsent) && validName(hero.editName) && validAge(hero.editAge),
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
    onAskDelete: hero.setPendingDelete,
    removeHero: actions.removeHero,
    onStartCreate: actions.startCreate,
    onPhoto: (file: File | null) => {
      hero.setPhoto(file);
      hero.setPhotoRemoved(file === null);
    },
    onConsent: hero.setConsent,
    onStyle: story.setStyleId,
    onSuggest: () => setPanel("suggest"),
    onSuggestBack: () => setPanel("profile"),
    onSuggestionSent: suggestionThanks.show,
    reviewFailedOrder,
    onAnother: () => { setRequestId(crypto.randomUUID()); actions.startAnother(); },
    closeEditor: actions.closeEditor,
    saveEdit: actions.saveEdit,
    goBack,
    goNext,
    openPanel: actions.openPanel,
    showFlow: () => {
      setPanelWait(null);
      setPlan(null);
      if (step === "shop") setStep("hero");
      if (panel !== null) setPanel(null);
    },
  };
}

export type BookWizard = ReturnType<typeof useBookWizard>;

