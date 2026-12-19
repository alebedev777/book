import { useState } from "react";
import type { Register, Scene } from "./wizard";

export function useStoryDraft(initialStyleId: string | null, resetTalk: () => void) {
  const [doorId, setDoorId] = useState<string | null>(null);
  const [classId, setClassId] = useState<string | null>(null);
  const [whoId, setWhoId] = useState<string | null>(null);
  const [whoCustom, setWhoCustom] = useState("");
  const [sceneId, setSceneId] = useState<Scene | null>(null);
  const [sceneCustom, setSceneCustom] = useState("");
  const [problem, setProblem] = useState("");
  const [ownTheme, setOwnTheme] = useState("");
  const [register, setRegister] = useState<Register>("life");
  const [styleId, setStyleId] = useState<string | null>(initialStyleId);

  function chooseDoor(id: string) {
    if (id === doorId) return;
    setProblem("");
    setRegister("life");
    setDoorId(id);
    setClassId(null);
    setWhoId(null);
    setWhoCustom("");
    setSceneId(null);
    setSceneCustom("");
  }

  function chooseClass(id: string, initialRegister: Register = "life") {
    if (id === classId) return;
    setProblem("");
    setRegister(initialRegister);
    setClassId(id);
    setWhoId(null);
    setWhoCustom("");
    setSceneId(null);
    setSceneCustom("");
  }

  function clearStory() {
    setDoorId(null);
    setClassId(null);
    setWhoId(null);
    setWhoCustom("");
    setSceneId(null);
    setSceneCustom("");
    setProblem("");
    setOwnTheme("");
    setRegister("life");
    resetTalk();
  }

  return {
    doorId,
    classId,
    whoId,
    setWhoId,
    whoCustom,
    setWhoCustom,
    sceneId,
    setSceneId,
    sceneCustom,
    setSceneCustom,
    problem,
    setProblem,
    ownTheme,
    setOwnTheme,
    register,
    setRegister,
    styleId,
    setStyleId,
    chooseDoor,
    chooseClass,
    clearStory,
  };
}
