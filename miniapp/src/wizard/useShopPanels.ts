import { useEffect, useState, type Dispatch, type SetStateAction } from "react";
import { type BookProduct } from "../shop/BookPacks";
import { fetchMe, type Me } from "../api/api";
import type { Period } from "../api/apiTypes";
import {
  initialPanel,
  initialPickedBooks,
  initialPrintId,
  initialShopRequested,
  sessionJson,
} from "./sessionStore";
import { useSuggestionThanks } from "./useSuggestionThanks";
import type { Panel } from "../ui/WizardChrome";

export function useShopPanels(input: {
  initData: string;
  loaded: boolean;
  refreshBooks: () => Promise<void> | void;
  setMe: Dispatch<SetStateAction<Me | null>>;
  books: { id: string }[] | null;
  booksError: string | null;
  referrals: unknown;
}) {
  const { initData, loaded, refreshBooks, setMe, books, booksError, referrals } = input;
  const [panel, setPanel] = useState<Panel | null>(initialPanel);
  const [bookProduct, setBookProduct] = useState<BookProduct>("single");
  const [plan, setPlan] = useState<"single" | "subscription" | null>(null);
  const [shopRequested, setShopRequested] = useState(initialShopRequested);
  const [scheduleDrafts, setScheduleDrafts] = useState<Record<string, Pick<Period, "style" | "clock" | "theme" | "send"> | undefined>>({});
  const [panelWait, setPanelWait] = useState<Panel | null>(null);
  const suggestionThanks = useSuggestionThanks(setPanel);
  const [suggestion, setSuggestion] = useState(() => sessionJson("miniapp-suggestion", ""));
  const [pickedBooks, setPickedBooks] = useState(initialPickedBooks);
  const [voicePack, setVoicePack] = useState(() => sessionJson("miniapp-voice-pack", 0));
  const [printing, setPrinting] = useState(initialPrintId);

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
  useEffect(() => {
    if (!panelWait) return;
    const ready = panelWait === "referrals" ? referrals !== null : books !== null || !!booksError;
    if (!ready) return;
    setPanel(panelWait);
    setPanelWait(null);
  }, [panelWait, books, booksError, referrals]);

  return {
    panel, setPanel, bookProduct, setBookProduct, plan, setPlan,
    shopRequested, setShopRequested, scheduleDrafts, setScheduleDrafts,
    panelWait, setPanelWait, suggestion, setSuggestion, pickedBooks, setPickedBooks,
    voicePack, setVoicePack, printing, setPrinting, suggestionThanks,
  };
}
