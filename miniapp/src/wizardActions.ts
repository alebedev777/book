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
import { orderForm } from "./orderForm";
import type { useOwnTalk } from "./ownTalk";
import { useHeroDraft } from "./useHeroDraft";
import { useStoryDraft } from "./useStoryDraft";
import { compressImage, explain, TELEGRAM_HINT, type Step } from "./wizard";
import type { Panel } from "./WizardChrome";

type Hero = ReturnType<typeof useHeroDraft>;
type Story = ReturnType<typeof useStoryDraft>;
type Talk = ReturnType<typeof useOwnTalk>;

export function wizardActions(input: {
  hero: Hero;
  story: Story;
  talk: Talk;
  initData: string;
  telegramUser: { id: number; first_name?: string; last_name?: string | null; username?: string | null; photo_url?: string | null } | null;
  setError: Dispatch<SetStateAction<string | null>>;
  setLoading: Dispatch<SetStateAction<boolean>>;
  setMe: Dispatch<SetStateAction<Me | null>>;
  setStep: Dispatch<SetStateAction<Step>>;
  setOrder: Dispatch<SetStateAction<Order | null>>;
  step: Step;
  flow: Step[];
  hasSaved: boolean;
  own: boolean;
  canAdvance: boolean;
  facts: { whoOwn?: string; sceneOwn?: string };
  panel: Panel | null;
  setPanel: Dispatch<SetStateAction<Panel | null>>;
  setPanelWait: Dispatch<SetStateAction<Panel | null>>;
  booksReady: boolean;
  referralsReady: boolean;
}) {
  const {
    hero, story, talk: ownTalk, initData, telegramUser, setError, setLoading, setMe, setStep, setOrder,
    step, flow, hasSaved, own, canAdvance, facts, panel, setPanel, setPanelWait, booksReady, referralsReady,
  } = input;

  function chooseLook(character: Character, style: string) {
    hero.setCreating(false);
    hero.setCharacterId(character.id);
    hero.setPickedStyleId(style);
    story.setStyleId(style);
    hero.setChildName(character.name);
    hero.setChildAge(character.age ? String(character.age) : "");
    hero.setPhoto(null);
  }

  function chooseDraft(character: Character) {
    hero.setCreating(false);
    hero.setCharacterId(character.id);
    hero.setPickedStyleId(null);
    hero.setChildName(character.name);
    hero.setChildAge(character.age ? String(character.age) : "");
    hero.setPhoto(null);
  }

  function startCreate() {
    hero.setEditor(null);
    hero.setPendingDelete(null);
    hero.setCreating(true);
    hero.setPickedStyleId(null);
    hero.setChildName("");
    hero.setChildAge("");
    hero.setPhoto(null);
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
    if (!hero.editor || hero.editName.trim().length < 2) return;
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
        hero.setPickedStyleId(null);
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
    if (hero.editor) {
      closeEditor();
      return;
    }
    if (step === "hero" && hero.creating && hasSaved) {
      hero.setCreating(false);
      hero.setCharacterId(null);
      hero.setPickedStyleId(null);
      hero.setChildName("");
      hero.setChildAge("");
      hero.setPhoto(null);
      hero.setConsent(false);
      setError(null);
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
          styleId: story.styleId,
          own,
          ownTheme: story.ownTheme,
          doorId: story.doorId,
          classId: story.classId,
          who: facts.whoOwn || story.whoId || "",
          scene: facts.sceneOwn || story.sceneId || "",
          problem: story.problem,
          register: story.register,
        }),
      );
      setMe((current) =>
        current?.gift_available
          ? { ...current, gift_available: false }
          : current && current.payments_enabled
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
    if (!hero.photo || !hero.consent || hero.childName.trim().length < 2) return;
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("init_data", initData);
      form.append("child_name", hero.childName.trim());
      if (hero.childAge) form.append("child_age", hero.childAge);
      form.append("consent", "true");
      form.append("photo", await compressImage(hero.photo), "photo.jpg");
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
      hero.setConsent(false);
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
    hero.setPickedStyleId(null);
    hero.setCreating(false);
    hero.setPhoto(null);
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
    if (panel === next) {
      setPanelWait(null);
      setPanel(null);
      return;
    }
    const ready = next === "referrals" ? referralsReady : booksReady;
    if (ready) {
      setPanelWait(null);
      setPanel(next);
      return;
    }
    setPanelWait(next);
  }

  return {
    chooseLook, chooseDraft, startCreate, beginEdit, closeEditor, saveEdit, removeHero,
    goBack, submitOrder, saveHero, goNext, startAnother, openPanel,
  };
}
