import { useCallback, useState } from "react";
import type { Character } from "./api";
import { useObjectUrl } from "./useObjectUrl";

export function useHeroDraft() {
  const [creating, setCreating] = useState(false);
  const [characterId, setCharacterId] = useState<string | null>(null);
  const [pickedStyleId, setPickedStyleId] = useState<string | null>(null);
  const [childName, setChildName] = useState("");
  const [childAge, setChildAge] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [photoRemoved, setPhotoRemoved] = useState(false);
  const photoUrl = useObjectUrl(photo);
  const [consent, setConsent] = useState(false);
  const [editor, setEditor] = useState<Character | null>(null);
  const [editName, setEditName] = useState("");
  const [editAge, setEditAge] = useState("");
  const [editPhoto, setEditPhoto] = useState<File | null>(null);
  const editPhotoUrl = useObjectUrl(editPhoto);
  const [pendingDelete, setPendingDelete] = useState<string | null>(null);
  const askCreate = useCallback(() => setCreating(true), []);

  return {
    creating,
    setCreating,
    characterId,
    setCharacterId,
    pickedStyleId,
    setPickedStyleId,
    childName,
    setChildName,
    childAge,
    setChildAge,
    photo,
    setPhoto,
    photoRemoved,
    setPhotoRemoved,
    photoUrl,
    consent,
    setConsent,
    editor,
    setEditor,
    editName,
    setEditName,
    editAge,
    setEditAge,
    editPhoto,
    setEditPhoto,
    editPhotoUrl,
    pendingDelete,
    setPendingDelete,
    askCreate,
  };
}
