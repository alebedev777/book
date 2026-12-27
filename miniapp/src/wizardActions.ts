import type { Dispatch, SetStateAction } from "react";
import {
  createCharacter,
  createOrder,
  deleteCharacter,
  fetchMe,
  updateCharacter,
  type Character,
  type Me,
  type Order,
} from "./api";
import { contextOf } from "./childContext";
import { orderForm, type BookSource } from "./orderForm";
import type { useOwnTalk } from "./ownTalk";
import { validAge, validName } from "./heroValidation";
import { useHeroDraft } from "./useHeroDraft";
import { useStoryDraft } from "./useStoryDraft";
import { releaseKeyboard } from "./telegram";
import { withCharacter, compressImage, explain, latestReadyLook, TELEGRAM_HINT, type Step } from "./wizard";
import type { Panel } from "./WizardChrome";

type Hero = ReturnType<typeof useHeroDraft>;
type Story = ReturnType<typeof useStoryDraft>;
type Talk = ReturnType<typeof useOwnTalk>;

export function wizardActions(input: {
  source: BookSource;
  onFirstMini: () => void;
  requestId: string;
  hero: Hero;
  story: Story;
  talk: Talk;
  initData: string;
  me: Me | null;
  setError: Dispatch<SetStateAction<string | null>>;
  setLoading: Dispatch<SetStateAction<boolean>>;
  setMe: Dispatch<SetStateAction<Me | null>>;
  setStep: Dispatch<SetStateAction<Step>>;
  setOrder: Dispatch<SetStateAction<Order | null>>;
  step: Step;
  flow: Step[];
  hasSaved: boolean;
  own: boolean;
  ownTheme: string;
  canAdvance: boolean;
  facts: { whoOwn?: string; sceneOwn?: string };
  panel: Panel | null;
  setPanel: Dispatch<SetStateAction<Panel | null>>;
  setPanelWait: Dispatch<SetStateAction<Panel | null>>;
  booksReady: boolean;
  referralsReady: boolean;
}) {
  const {
    hero, story, talk: ownTalk, initData, me, setError, setLoading, setMe, setStep, setOrder,
    step, flow, hasSaved, own, canAdvance, facts, panel, setPanel, setPanelWait, booksReady, referralsReady,
  } = input;

  function chooseLook(character: Character, style: string) {
    hero.setCreating(false);
    hero.setCharacterId(character.id);
    story.setStyleId(style);
    hero.setChildName(character.name);
    hero.setChildAge(character.age ? String(character.age) : "");
    hero.setPhoto(null);
    hero.setPhotoRemoved(false);
  }

  function chooseDraft(character: Character) {
    hero.setCreating(false);
    hero.setCharacterId(character.id);
    hero.setChildName(character.name);
    hero.setChildAge(character.age ? String(character.age) : "");
    hero.setPhoto(null);
    hero.setPhotoRemoved(false);
  }

  function startCreate() {
    hero.setEditor(null);
    hero.setPendingDelete(null);
    hero.setResumeCharacterId(hero.characterId);
    hero.setCreating(true);
    hero.setCharacterId(null);
    hero.setChildName("");
    hero.setChildAge("");
    hero.setPhoto(null);
    hero.setPhotoRemoved(false);
    hero.setConsent(false);
  }

  function beginEdit(character: Character) {
    hero.setPendingDelete(null);
    hero.setEditor(character);
    hero.setEditName(character.name);
    hero.setEditAge(character.age ? String(character.age) : "");
    hero.setEditPhoto(null);
    setError(null);
  }

  function closeEditor() {
    hero.setEditor(null);
    hero.setEditPhoto(null);
  }

  async function saveEdit() {
    if (!hero.editor || !validName(hero.editName) || !validAge(hero.editAge)) return;
    if (!initData) {
      setError(TELEGRAM_HINT);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("init_data", initData);
      form.append("child_name", hero.editName.trim());
      form.append("child_age", hero.editAge);
      if (hero.editPhoto) form.set("consent", "true");
      if (hero.editPhoto) form.append("photo", await compressImage(hero.editPhoto), "photo.jpg");
      const updated = await updateCharacter(hero.editor.id, form);
      setMe((current) =>
        current
          ? { ...current, characters: current.characters.map((item) => (item.id === updated.id ? updated : item)) }
          : current,
      );
      if (hero.characterId === updated.id) {
        const ready = updated.looks.find((look) => look.status === "ready" && look.image_url);
        if (ready && !hero.editPhoto) chooseLook(updated, ready.style_id);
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
      if (hero.characterId === character.id) {
        hero.setCharacterId(null);
        hero.setChildName("");
        hero.setChildAge("");
      }
      hero.setPendingDelete(null);
    } catch (reason) {
      setError(explain(reason));
    } finally {
      setLoading(false);
    }
  }

  function goBack() {
    releaseKeyboard();
    if (hero.editor) {
      closeEditor();
      return;
    }
    if (step === "hero" && hero.creating && hasSaved) {
      hero.setCreating(false);
      const resume = hero.resumeCharacterId;
      hero.setResumeCharacterId(null);
      hero.setChildName("");
      hero.setChildAge("");
      hero.setPhoto(null);
      hero.setPhotoRemoved(false);
      hero.setConsent(false);
      setError(null);
      if (resume) {
        const character = me?.characters.find((item) => item.id === resume);
        if (character) {
          const look = latestReadyLook(character);
          if (look) chooseLook(character, look.style_id);
          else chooseDraft(character);
        }
      }
      return;
    }
    const index = flow.indexOf(step);
    if (index > 0) setStep(flow[index - 1]);
    setError(null);
  }

  async function submitOrder() {
    if (!story.styleId || !hero.characterId) return;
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
          characterId: hero.characterId,
          styleId: story.styleId, source: input.source, requestId: input.requestId,
          own,
          ownTheme: input.ownTheme,
          doorId: story.doorId,
          classId: story.classId,
          who: facts.whoOwn || story.whoId || "",
          scene: facts.sceneOwn || story.sceneId || "",
          problem: story.problem,
          register: story.register,
        }),
      );
      void fetchMe(initData).then(setMe).catch(() => undefined);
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
    const existing = !hero.creating && hero.characterId
      ? me?.characters.find((item) => item.id === hero.characterId) : null;
    if ((!hero.photo && (hero.photoRemoved || !existing?.photo_url)) || !hero.consent || !validName(hero.childName) || !validAge(hero.childAge)) return;
    const next = me?.store ? "hero" : flow[flow.indexOf("photo") + 1] ?? "door";
    if (existing && !hero.photo) {
      setStep(next);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("init_data", initData);
      form.append("child_name", hero.childName.trim());
      if (hero.childAge) form.append("child_age", hero.childAge);
      form.append("consent", "true");
      if (hero.photo) form.append("photo", await compressImage(hero.photo), "photo.jpg");
      const profile = me ?? await fetchMe(initData);
      const created = existing ? await updateCharacter(existing.id, form) : await createCharacter(form);
      setMe((current) => withCharacter(current ?? profile, created));
      chooseDraft(created);
      hero.setConsent(true);
      if (!hasSaved && profile.store && profile.gift_available) input.onFirstMini();
      else setStep(next);
    } catch (reason) {
      setError(explain(reason));
    } finally {
      setLoading(false);
    }
  }

  function goNext() {
    releaseKeyboard();
    if (!canAdvance) return;
    if (step === "hero" && !hero.creating && hero.characterId) {
      const character = me?.characters.find((item) => item.id === hero.characterId) ?? null;
      const context = contextOf(character);
      setStep(context.profile_status === "unseen" ? "child_profile" : context.people_status === "unseen" ? "near_people" : "door");
      return;
    }
    if (step === "confirm") {
      void submitOrder();
      return;
    }
    if (step === "photo") {
      void saveHero();
      return;
    }
    if (step === "own") {
      const text = ownTalk.story();
      if (text.trim().length < 2) return;
      story.setOwnTheme(text);
      const index = flow.indexOf("own");
      if (index >= 0) setStep(flow[index + 1]);
      return;
    }
    const index = flow.indexOf(step);
    if (index >= 0 && canAdvance) setStep(flow[index + 1]);
  }

  function startAnother() {
    setOrder(null);
    story.clearStory();
    hero.setCharacterId(null);
    hero.setCreating(false);
    hero.setPhoto(null);
    hero.setPhotoRemoved(false);
    hero.setConsent(false);
    setStep("hero");
    setError(null);
    if (initData) {
      fetchMe(initData)
        .then(setMe)
        .catch(() => undefined);
    }
  }

  function openPanel(next: Panel) {
    if ((next === "referrals" && !referralsReady) || (next === "books" && !booksReady)) {
      setPanelWait(next);
      return;
    }
    setPanelWait(null);
    if (panel !== next) setPanel(next);
  }

  return {
    chooseLook, chooseDraft, startCreate, beginEdit, closeEditor, saveEdit, removeHero,
    goBack, saveHero, goNext, startAnother, openPanel,
  };
}

