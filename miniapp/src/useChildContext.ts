import { useEffect, useState, type Dispatch, type SetStateAction } from "react";
import type { Character, ChildProfile, Me, NearPerson } from "./apiTypes";
import { contextOf, removePerson, saveContext, savePerson, type PersonInput } from "./childContext";
import { explain, withCharacter, type Step } from "./wizard";

export function useChildContext(input: {
  character: Character | null;
  initData: string;
  loading: boolean;
  setLoading: Dispatch<SetStateAction<boolean>>;
  setError: Dispatch<SetStateAction<string | null>>;
  setMe: Dispatch<SetStateAction<Me | null>>;
  setStep: Dispatch<SetStateAction<Step>>;
}) {
  const { character, initData, loading, setLoading, setError, setMe, setStep } = input;
  const [profile, setProfile] = useState<ChildProfile>(() => contextOf(character).profile);
  const [editing, setEditing] = useState(false);
  const [personEditor, setPersonEditor] = useState<NearPerson | "new" | null>(null);
  useEffect(() => { setProfile(contextOf(character).profile); }, [character?.id, character?.context?.profile]);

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
  function open(target: Character, step: "child_profile" | "near_people") {
    setEditing(true);
    setPersonEditor(null);
    setProfile(contextOf(target).profile);
    setStep(step);
    setError(null);
  }
  function finishProfile(skip = false) {
    if (!character) return;
    void mutate(() => saveContext(character.id, initData, skip
      ? { profile_status: "skipped" }
      : { profile, profile_status: "completed" }), (next) => {
      setStep(editing ? "hero" : contextOf(next).people_status === "unseen" ? "near_people" : "door");
      setEditing(false);
    });
  }
  function finishPeople(skip = false) {
    if (!character || personEditor) return;
    void mutate(() => saveContext(character.id, initData, { people_status: skip ? "skipped" : "completed" }), () => {
      setStep(editing ? "hero" : "door");
      setEditing(false);
    });
  }
  function back(step: "child_profile" | "near_people") {
    if (loading) return;
    if (personEditor) { setPersonEditor(null); setError(null); return; }
    setStep(step === "near_people" && !editing ? "child_profile" : "hero");
    setEditing(false);
    setError(null);
  }
  return {
    profile, setProfile, editing, open, back, finishProfile, finishPeople, personEditor, setPersonEditor,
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
