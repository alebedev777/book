import { useEffect, useRef } from "react";

export function useEnterAdvance(goNext: () => void, editing: boolean) {
  const goNextRef = useRef(goNext);
  const editingRef = useRef(editing);
  goNextRef.current = goNext;
  editingRef.current = editing;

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
  }, []);
}
