import type { Character, ChildContext, ChildProfile, NearPerson } from "../api/apiTypes";
import { demoPhoto, demoProfile, isDemo, saveDemoCharacter } from "../api/demo";
import { errorDetail, readJson } from "../api/http";
import { compressImage } from "./wizard";

export function emptyProfile(): ChildProfile {
  return {
    temperament: [], new_places: [], family_rituals: [], calming: [], interests: [],
    setbacks: [], personal_detail: "", avoid: [], life_events: [],
  };
}
export function contextOf(character: Character | null): ChildContext {
  const context = character?.context;
  return { profile_status: "unseen", people_status: "unseen", people: [], ...context,
    profile: { ...emptyProfile(), ...context?.profile } };
}
export type ContextPatch = Partial<Pick<ChildContext, "profile" | "profile_status" | "people_status">>;
export type PersonInput = Omit<NearPerson, "id" | "photo_url"> & { photo_consent: boolean; remove_photo: boolean };
const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function responseCharacter(response: Response): Promise<Character> {
  const body = await readJson(response);
  if (!response.ok) {
    throw new Error(errorDetail(body, "Не удалось сохранить. Проверьте поля и попробуйте ещё раз."));
  }
  return body as Character;
}
function demoCharacter(id: string): Character {
  const character = demoProfile().characters.find((item) => item.id === id);
  if (!character) throw new Error("Ребёнок не найден.");
  return character;
}
export async function saveContext(id: string, initData: string, patch: ContextPatch): Promise<Character> {
  if (isDemo()) {
    const character = demoCharacter(id);
    return saveDemoCharacter({ ...character, context: { ...contextOf(character), ...patch } });
  }
  const form = new FormData();
  form.set("init_data", initData);
  form.set("payload", JSON.stringify(patch));
  return responseCharacter(await fetch(`${API}/api/characters/${id}/context`, { method: "PATCH", body: form }));
}
export async function savePerson(id: string, personId: string, initData: string, input: PersonInput, photo: File | null): Promise<Character> {
  const image = photo && input.photo_consent ? await compressImage(photo) : null;
  if (isDemo()) {
    const character = demoCharacter(id);
    const context = contextOf(character);
    const existing = context.people.find((person) => person.id === personId);
    const person: NearPerson = {
      id: personId, role: input.role, name: input.name, description: input.description,
      frequency: input.frequency, in_stories: input.in_stories,
      photo_url: image ? await demoPhoto(image) : input.remove_photo ? null : existing?.photo_url ?? null,
    };
    return saveDemoCharacter({ ...character, context: { ...context, people: [...context.people.filter((item) => item.id !== personId), person] } });
  }
  const form = new FormData();
  form.set("init_data", initData);
  form.set("payload", JSON.stringify(input));
  if (image) form.set("photo", image, "photo.jpg");
  return responseCharacter(await fetch(`${API}/api/characters/${id}/people/${personId}`, { method: "PUT", body: form }));
}
export async function removePerson(id: string, personId: string, initData: string): Promise<Character> {
  if (isDemo()) {
    const character = demoCharacter(id);
    const context = contextOf(character);
    return saveDemoCharacter({ ...character, context: { ...context, people: context.people.filter((person) => person.id !== personId) } });
  }
  const body = new URLSearchParams({ init_data: initData });
  return responseCharacter(await fetch(`${API}/api/characters/${id}/people/${personId}`, { method: "DELETE", body }));
}
