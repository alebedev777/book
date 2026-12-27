import { useState, type Dispatch, type SetStateAction } from "react";
import type { Character, ChildProfile, Me, NearPerson } from "../api/apiTypes";
import { contextOf, removePerson, saveContext, savePerson, type PersonInput } from "./childContext";
import { explain, withCharacter, type Step } from "./wizard";

export function useChildContext(input: {
  character: Character | null;
  flow: Step[];
  initData: string;
  loading: boolean;
  setLoading: Dispatch<SetStateAction<boolean>>;
  setError: Dispatch<SetStateAction<string | null>>;
  setMe: Dispatch<SetStateAction<Me | null>>;
  setStep: Dispatch<SetStateAction<Step>>;
}) {
  const { character, initData, loading, setLoading, setError, setMe, setStep, flow } = input;
  const [draft, setDraft] = useState<{ id: string; profile: ChildProfile } | null>(null);
  const profile = draft && draft.id === character?.id ? draft.profile : contextOf(character).profile;
  function setProfile(value: ChildProfile) {
    if (character) setDraft({ id: character.id, profile: value });
  }
  const [returnTo, setReturnTo] = useState<"hero" | "door" | "shop" | null>(null);
  const [personEditor, setPersonEditor] = useState<NearPerson | "new" | null>(null);

  async function mutate(task: () => Promise<Character>, done?: (next: Character) => void) {
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      const next = await task();
      setMe((current) => current ? withCharacter(current, next) : current);
      done?.(next);
    } catch (reason) { setError(explain(reason)); }
    finally { setLoading(false); }
  }
  function open(step: "child_profile" | "near_people", from: NonNullable<typeof returnTo> = "hero") {
    setReturnTo(from);
    setPersonEditor(null);
    setDraft(null);
    setStep(step);
    setError(null);
  }
  const editingProfile = returnTo !== null || contextOf(character).profile_status !== "unseen";
  function finishProfile(skip = false) {
    if (!character || (skip && editingProfile)) return;
    void mutate(() => saveContext(character.id, initData, skip
      ? { profile_status: "skipped" }
      : { profile, profile_status: "completed" }), () => {
      setDraft(null);
      setStep(returnTo ?? flow[flow.indexOf("child_profile") + 1] ?? "door");
      setReturnTo(null);
    });
  }
  function finishPeople(skip = false) {
    if (!character || personEditor) return;
    void mutate(() => saveContext(character.id, initData, { people_status: skip ? "skipped" : "completed" }), () => {
      setStep(returnTo ?? "door");
      setReturnTo(null);
    });
  }
  function back(step: "child_profile" | "near_people") {
    if (loading) return;
    if (personEditor) { setPersonEditor(null); setError(null); return; }
    setDraft(null);
    setStep(returnTo ?? flow[flow.indexOf(step) - 1] ?? "hero");
    setReturnTo(null);
    setError(null);
  }
  return {
    profile, setProfile, editingProfile, editing: returnTo !== null, open, back, finishProfile, finishPeople, personEditor, setPersonEditor,
    savePerson: (personId: string, values: PersonInput, photo: File | null) => {
      if (!character) return;
      return mutate(() => savePerson(character.id, personId, initData, values, photo), () => setPersonEditor(null));
    },
    removePerson: (personId: string) => {
      if (!character) return;
      return mutate(() => removePerson(character.id, personId, initData));
    },
  };
}
