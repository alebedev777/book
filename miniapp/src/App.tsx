import { useCallback, useEffect, useRef, useState } from "react";
import {
  createCharacter,
  createOrder,
  deleteCharacter,
  fetchMe,
  getOrder,
  updateCharacter,
  type Character,
  type Order,
} from "./api";
import { Arrival } from "./Arrival";
import { DeleteSheet } from "./DeleteSheet";
import { orderForm } from "./orderForm";
import { useOwnTalk } from "./ownTalk";
import { screenCopy } from "./screenCopy";
import { useBookSession } from "./useBookSession";
import { useObjectUrl } from "./useObjectUrl";
import { WizardStage } from "./WizardStage";
import { canMove, storySelection } from "./wizardView";
import {
  bookFlow,
  compressImage,
  coverPortraitUrl,
  explain,
  latestReadyLook,
  OWN_DOOR,
  TELEGRAM_HINT,
  type Register,
  type Scene,
  type Step,
} from "./wizard";
import { WizardDock, WizardHeader, type Panel } from "./WizardChrome";

export function App() {
  const [step, setStep] = useState<Step>("hero");
  const [creating, setCreating] = useState(false);
  const askCreate = useCallback(() => setCreating(true), []);
  const session = useBookSession(askCreate);
  const { initData, telegramUser, me, setMe } = session;

  const [characterId, setCharacterId] = useState<string | null>(null);
  const [pickedStyleId, setPickedStyleId] = useState<string | null>(null);
  const [doorId, setDoorId] = useState<string | null>(null);
  const [classId, setClassId] = useState<string | null>(null);
  const [whoId, setWhoId] = useState<string | null>(null);
  const [whoCustom, setWhoCustom] = useState("");
  const [sceneId, setSceneId] = useState<Scene | null>(null);
  const [sceneCustom, setSceneCustom] = useState("");
  const [problem, setProblem] = useState("");
  const [ownTheme, setOwnTheme] = useState("");
  const ownTalk = useOwnTalk();
  const [register, setRegister] = useState<Register>("life");
  const [styleId, setStyleId] = useState<string | null>(session.styles[0]?.id ?? null);
  const [childName, setChildName] = useState("");
  const [childAge, setChildAge] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const photoUrl = useObjectUrl(photo);
  const [consent, setConsent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [order, setOrder] = useState<Order | null>(null);
  const [editor, setEditor] = useState<Character | null>(null);
  const [editName, setEditName] = useState("");
  const [editAge, setEditAge] = useState("");
  const [editPhoto, setEditPhoto] = useState<File | null>(null);
  const editPhotoUrl = useObjectUrl(editPhoto);
  const [pendingDelete, setPendingDelete] = useState<string | null>(null);
  const [panel, setPanel] = useState<Panel | null>(null);
  const [panelWait, setPanelWait] = useState<Panel | null>(null);
  const goNextRef = useRef<() => void>(() => {});
  const editingRef = useRef(false);

  useEnterBetweenNameAndAge(goNextRef, editingRef);

  useEffect(() => {
    if (!order?.id || order.status === "done" || order.status === "failed") return;
    const timer = setInterval(async () => {
      try {
        const next = await getOrder(order.id, initData);
        setOrder(next);
        if (next.status === "done" || next.status === "failed") clearInterval(timer);
      } catch {
        /* retry */
      }
    }, 2500);
    return () => clearInterval(timer);
  }, [order?.id, order?.status, initData]);

  useEffect(() => {
    if (!me || characterId || creating) return;
    for (const character of me.characters) {
      const look = latestReadyLook(character);
      if (!look) continue;
      setCharacterId(character.id);
      setPickedStyleId(look.style_id);
      setStyleId(look.style_id);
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
  }, [me, characterId, creating]);

  const looksPending = me?.characters.some((character) => character.looks.some((look) => look.status === "pending"));

  useEffect(() => {
    if (!initData || !looksPending) return;
    const timer = setInterval(() => {
      fetchMe(initData)
        .then(setMe)
        .catch(() => undefined);
    }, 3000);
    return () => clearInterval(timer);
  }, [initData, looksPending, setMe]);

  useEffect(() => {
    if (order?.status !== "done" || !initData) return;
    fetchMe(initData)
      .then(setMe)
      .catch(() => undefined);
  }, [order?.status, initData, setMe]);

  const own = doorId === OWN_DOOR;
  const facts = storySelection({
    doors: session.doors,
    styles: session.styles,
    doorId,
    classId,
    whoId,
    whoCustom,
    sceneId,
    sceneCustom,
    styleId,
    own,
    register,
  });
  const savedCharacters = me?.characters ?? [];
  const deleting = savedCharacters.find((item) => item.id === pendingDelete) ?? null;
  const hasSaved = savedCharacters.length > 0;
  const showCreateForm = creating || !hasSaved;
  const flow = bookFlow(showCreateForm, own);
  const selectedCharacter = savedCharacters.find((item) => item.id === characterId) ?? null;
  const portraitUrl = coverPortraitUrl(selectedCharacter, photoUrl, creating);
  const paymentsOn = me?.payments_enabled ?? false;
  const creditsLeft = !paymentsOn || (me?.books_balance ?? 0) > 0;
  const canAdvance = canMove({
    step,
    canHeroNext: showCreateForm ? childName.trim().length >= 2 : characterId !== null,
    canPhotoNext: photo !== null && consent,
    canDoorNext: doorId !== null,
    canClassNext: facts.canClassNext,
    canOwnNext: ownTalk.canNext,
    canStyleNext: styleId !== null,
    creditsLeft,
  });

  function chooseDoor(id: string) {
    setDoorId(id);
    setClassId(null);
    setWhoId(null);
    setWhoCustom("");
    setSceneId(null);
    setSceneCustom("");
  }

  function chooseClass(id: string) {
    setClassId(id);
    setWhoId(null);
    setWhoCustom("");
    setSceneId(null);
    setSceneCustom("");
  }

  function chooseLook(character: Character, style: string) {
    setCreating(false);
    setCharacterId(character.id);
    setPickedStyleId(style);
    setStyleId(style);
    setChildName(character.name);
    setChildAge(character.age ? String(character.age) : "");
    setPhoto(null);
  }

  function chooseDraft(character: Character) {
    setCreating(false);
    setCharacterId(character.id);
    setPickedStyleId(null);
    setChildName(character.name);
    setChildAge(character.age ? String(character.age) : "");
    setPhoto(null);
  }

  function startCreate() {
    setEditor(null);
    setPendingDelete(null);
    setCreating(true);
    setPickedStyleId(null);
    setChildName("");
    setChildAge("");
    setPhoto(null);
    setConsent(false);
  }

  function beginEdit(character: Character) {
    setPendingDelete(null);
    setEditor(character);
    setEditName(character.name);
    setEditAge(character.age ? String(character.age) : "");
    setEditPhoto(null);
    setError(null);
  }

  function closeEditor() {
    setEditor(null);
    setEditPhoto(null);
  }

  async function saveEdit() {
    if (!editor || editName.trim().length < 2) return;
    if (!initData) {
      setError(TELEGRAM_HINT);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("init_data", initData);
      form.append("child_name", editName.trim());
      form.append("child_age", editAge);
      if (editPhoto) form.append("photo", await compressImage(editPhoto), "photo.jpg");
      const updated = await updateCharacter(editor.id, form);
      setMe((current) =>
        current
          ? { ...current, characters: current.characters.map((item) => (item.id === updated.id ? updated : item)) }
          : current,
      );
      if (characterId === updated.id) {
        const ready = updated.looks.find((look) => look.status === "ready" && look.image_url);
        if (ready && !editPhoto) chooseLook(updated, ready.style_id);
        else chooseDraft(updated);
      }
      closeEditor();
    } catch (reason) {
      setError(explain(reason));
    } finally {
      setLoading(false);
    }
  }

  async function removeHero(character: Character) {
    if (!initData) {
      setError(TELEGRAM_HINT);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await deleteCharacter(character.id, initData);
      setMe((current) =>
        current ? { ...current, characters: current.characters.filter((item) => item.id !== character.id) } : current,
      );
      if (characterId === character.id) {
        setCharacterId(null);
        setPickedStyleId(null);
        setChildName("");
        setChildAge("");
      }
      setPendingDelete(null);
    } catch (reason) {
      setError(explain(reason));
    } finally {
      setLoading(false);
    }
  }

  function goBack() {
    if (editor) {
      closeEditor();
      return;
    }
    if (step === "hero" && creating && hasSaved) {
      setCreating(false);
      setCharacterId(null);
      setPickedStyleId(null);
      setChildName("");
      setChildAge("");
      setPhoto(null);
      setConsent(false);
      setError(null);
      return;
    }
    const index = flow.indexOf(step);
    if (index > 0) setStep(flow[index - 1]);
    setError(null);
  }

  async function submitOrder() {
    if (!styleId || !characterId) return;
    if (!initData) {
      setError(TELEGRAM_HINT);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const created = await createOrder(
        orderForm({
          initData,
          characterId,
          styleId,
          own,
          ownTheme,
          doorId,
          classId,
          who: facts.whoOwn || whoId || "",
          scene: facts.sceneOwn || sceneId || "",
          problem,
          register,
        }),
      );
      setMe((current) =>
        current && current.payments_enabled
          ? { ...current, books_balance: Math.max(0, current.books_balance - 1) }
          : current,
      );
      setStep("wait");
      setOrder({ id: created.id, status: created.status, progress_percent: 0 });
    } catch (reason) {
      setError(explain(reason));
    } finally {
      setLoading(false);
    }
  }

  async function saveHero() {
    if (!initData) {
      setError(TELEGRAM_HINT);
      return;
    }
    if (!photo || !consent || childName.trim().length < 2) return;
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("init_data", initData);
      form.append("child_name", childName.trim());
      if (childAge) form.append("child_age", childAge);
      form.append("consent", "true");
      form.append("photo", await compressImage(photo), "photo.jpg");
      const created = await createCharacter(form);
      setMe((current) => {
        const characters = [...(current?.characters ?? []).filter((item) => item.id !== created.id), created];
        return {
          user: current?.user ?? {
            telegram_user_id: telegramUser?.id ?? 0,
            first_name: telegramUser?.first_name ?? "",
            last_name: telegramUser?.last_name,
            username: telegramUser?.username,
            photo_url: telegramUser?.photo_url,
          },
          characters,
          books_balance: current?.books_balance ?? 0,
          books_purchased: current?.books_purchased ?? 0,
          amount_paid_minor: current?.amount_paid_minor ?? 0,
          referral_code: current?.referral_code ?? "",
          referral_link: current?.referral_link,
          payments_enabled: current?.payments_enabled ?? false,
          locale: current?.locale,
          support_username: current?.support_username,
        };
      });
      chooseDraft(created);
      setConsent(false);
      setStep("door");
    } catch (reason) {
      setError(explain(reason));
    } finally {
      setLoading(false);
    }
  }

  function goNext() {
    if (step === "confirm") {
      void submitOrder();
      return;
    }
    if (step === "photo") {
      void saveHero();
      return;
    }
    if (step === "own") {
      const story = ownTalk.story();
      if (story.trim().length < 2) return;
      setOwnTheme(story);
      const index = flow.indexOf("own");
      if (index >= 0) setStep(flow[index + 1]);
      return;
    }
    const index = flow.indexOf(step);
    if (index >= 0 && canAdvance) setStep(flow[index + 1]);
  }

  goNextRef.current = goNext;
  editingRef.current = editor !== null;

  function startAnother() {
    setOrder(null);
    setDoorId(null);
    setClassId(null);
    setWhoId(null);
    setWhoCustom("");
    setSceneId(null);
    setSceneCustom("");
    setProblem("");
    setOwnTheme("");
    ownTalk.reset();
    setRegister("life");
    setCharacterId(null);
    setPickedStyleId(null);
    setCreating(false);
    setPhoto(null);
    setConsent(false);
    setStep("hero");
    setError(null);
    if (initData) {
      fetchMe(initData)
        .then(setMe)
        .catch(() => undefined);
    }
  }

  const picking = step === "hero" && !creating && hasSaved;
  const copy = screenCopy({
    panel,
    step,
    picking,
    orderDone: order?.status === "done",
    factStands: Boolean(facts.storyClass?.fact_stands),
  });
  const stepNumber = !panel && step !== "wait" && flow.indexOf(step) >= 0 ? flow.indexOf(step) + 1 : null;

  function openPanel(next: Panel) {
    if (panel === next) {
      setPanelWait(null);
      setPanel(null);
      return;
    }
    const ready = next === "referrals" ? session.referrals !== null : session.books !== null;
    if (ready) {
      setPanelWait(null);
      setPanel(next);
      return;
    }
    setPanelWait(next);
  }

  useEffect(() => {
    if (!panelWait) return;
    const ready = panelWait === "referrals" ? session.referrals !== null : session.books !== null;
    if (!ready) return;
    setPanel(panelWait);
    setPanelWait(null);
  }, [panelWait, session.books, session.referrals]);

  if (!session.profileReady) {
    return (
      <div className="app arrival-app">
        <Arrival />
      </div>
    );
  }

  const clientName = me?.user.first_name || telegramUser?.first_name || "Вы";
  const clientPhoto = me?.user.photo_url || telegramUser?.photo_url || null;

  return (
    <div className="app">
      {panel !== "suggest" && (
        <WizardHeader title={copy.title} lede={copy.lede} stepNumber={stepNumber} stepCount={flow.length} />
      )}
      <main className={panelWait ? "stage waiting" : panel === "suggest" ? "stage suggest-stage" : "stage"}>
        <div className="step-pane">
          <WizardStage
            panel={panel}
            step={step}
            initData={initData}
            books={session.books}
            booksError={session.booksError}
            referrals={session.referrals}
            me={me}
            doors={session.doors}
            styles={session.styles}
            doorId={doorId}
            door={facts.door}
            classId={classId}
            whoId={whoId}
            whoCustom={whoCustom}
            sceneId={sceneId}
            sceneCustom={sceneCustom}
            talk={ownTalk}
            problem={problem}
            register={register}
            creating={creating}
            hasSaved={hasSaved}
            editor={editor}
            savedCharacters={savedCharacters}
            characterId={characterId}
            pickedStyleId={pickedStyleId}
            childName={childName}
            childAge={childAge}
            editName={editName}
            editAge={editAge}
            editPhoto={editPhoto}
            editPhotoUrl={editPhotoUrl}
            photoUrl={photoUrl}
            consent={consent}
            styleId={styleId}
            classTitle={facts.classTitle}
            portraitUrl={portraitUrl}
            whoTitle={facts.whoTitle}
            sceneTitle={facts.sceneTitle}
            styleTitle={facts.styleTitle}
            registerLabel={facts.registerLabel}
            ownTheme={ownTheme}
            own={own}
            creditsLeft={creditsLeft}
            paymentsOn={paymentsOn}
            offlineCatalog={session.offlineCatalog}
            order={order}
            onChooseDoor={chooseDoor}
            onChooseClass={chooseClass}
            onWho={(id) => {
              setWhoId(id);
              setWhoCustom("");
            }}
            onWhoCustom={(value) => {
              setWhoCustom(value);
              if (value.trim()) setWhoId(null);
            }}
            onScene={(id) => {
              setSceneId(id);
              setSceneCustom("");
            }}
            onSceneCustom={(value) => {
              setSceneCustom(value);
              if (value.trim()) setSceneId(null);
            }}
            onProblem={setProblem}
            onRegister={setRegister}
            onChildName={setChildName}
            onChildAge={setChildAge}
            onEditName={setEditName}
            onEditAge={setEditAge}
            onEditPhoto={setEditPhoto}
            onChooseLook={chooseLook}
            onChooseDraft={chooseDraft}
            onBeginEdit={beginEdit}
            onAskDelete={setPendingDelete}
            onStartCreate={startCreate}
            onPhoto={setPhoto}
            onConsent={setConsent}
            onStyle={setStyleId}
            onSuggest={() => setPanel("suggest")}
            onSuggestBack={() => setPanel("profile")}
            onAnother={startAnother}
          />
        </div>
      </main>
      {error && <p className="error banner">{error}</p>}
      <WizardDock
        editing={editor !== null}
        loading={loading}
        step={step}
        showBack={step !== "wait" && (step !== "hero" || (creating && hasSaved))}
        canSave={editName.trim().length >= 2}
        canAdvance={canAdvance}
        creditsLeft={creditsLeft}
        onCancel={closeEditor}
        onSave={() => void saveEdit()}
        onBack={goBack}
        onNext={goNext}
        panel={panel}
        clientName={clientName}
        clientPhoto={clientPhoto}
        showStepActions={step !== "wait"}
        onOpenPanel={openPanel}
        onOpenFlow={() => {
          setPanelWait(null);
          if (panel !== null) setPanel(null);
        }}
      />
      {deleting && (
        <DeleteSheet
          character={deleting}
          loading={loading}
          onKeep={() => setPendingDelete(null)}
          onDelete={() => void removeHero(deleting)}
        />
      )}
    </div>
  );
}

function useEnterBetweenNameAndAge(goNextRef: { current: () => void }, editingRef: { current: boolean }) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Enter" || event.shiftKey) return;
      const target = event.target;
      if (!(target instanceof HTMLInputElement)) return;
      if (target.classList.contains("hero-form__name")) {
        event.preventDefault();
        const scope = target.closest(".hero-form") ?? document;
        scope.querySelector<HTMLInputElement>(".hero-form__age-input")?.focus({ preventScroll: true });
        return;
      }
      if (target.classList.contains("hero-form__age-input") && !editingRef.current) {
        event.preventDefault();
        target.blur();
        goNextRef.current();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [goNextRef, editingRef]);
}