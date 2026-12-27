import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  fetchBooks,
  fetchDoors,
  fetchMe,
  fetchReferrals,
  fetchStyles,
  type BookCard,
  type Door,
  type Me,
  type Referrals,
  type Style,
} from "./api";
import { FALLBACK_STYLES, LOCAL_DOORS } from "./catalog";
import { DEMO_BOOKS, demoProfile, DEMO_REFERRALS, isDemo } from "./demo";
import { getInitData, getTelegramUser, ready, bindViewport } from "./telegram";
import { explain, TELEGRAM_HINT } from "./wizard";

const PROFILE_TIMEOUT_MS = 2500;

export function useBookSession() {
  const [initData, setInitData] = useState(() => getInitData());
  const telegramUser = useMemo(() => getTelegramUser(), []);
  const demo = useMemo(() => isDemo(), []);
  const [me, setMe] = useState<Me | null>(null);
  const [doors, setDoors] = useState<Door[]>(LOCAL_DOORS);
  const [styles, setStyles] = useState<Style[]>(FALLBACK_STYLES);
  const [books, setBooks] = useState<BookCard[] | null>(null);
  const [booksError, setBooksError] = useState<string | null>(null);
  const [referrals, setReferrals] = useState<Referrals | null>(null);
  const [profileReady, setProfileReady] = useState(false);
  const [profileError, setProfileError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [offlineCatalog, setOfflineCatalog] = useState(false);

  const booksRequest = useRef(0);
  const refreshBooks = useCallback(async () => {
    const request = ++booksRequest.current;
    try {
      const next = await fetchBooks(initData);
      if (request !== booksRequest.current) return;
      setBooks(next);
      setBooksError(null);
    } catch (reason) {
      if (request === booksRequest.current) setBooksError(explain(reason));
    }
  }, [initData]);

  useEffect(() => {
    ready();
    return bindViewport();
  }, []);

  useEffect(() => {
    if (demo) {
      setMe(demoProfile());
      setBooks(DEMO_BOOKS);
      setReferrals(DEMO_REFERRALS);
      setProfileReady(true);
      return;
    }
    if (!initData) {
      setProfileError(TELEGRAM_HINT);
      setProfileReady(false);
      return;
    }

    let cancelled = false;
    setMe(null);
    setProfileReady(false);
    void refreshBooks();
    fetchReferrals(initData)
      .then((next) => {
        if (!cancelled) setReferrals(next);
      })
      .catch(() => {
        if (!cancelled) setReferrals({ count: 0, bonus_books: 3, invited: [] });
      });

    const slow = window.setTimeout(() => {
      if (!cancelled) {
        setProfileError("Профиль загружается дольше обычного. Можно подождать или повторить загрузку.");
      }
    }, PROFILE_TIMEOUT_MS);
    fetchMe(initData)
      .then(profile => {
        if (cancelled) return;
        setMe(profile);
        setProfileError("");
        setProfileReady(true);
      })
      .catch(() => {
        if (!cancelled) {
          setProfileError("Не удалось загрузить профиль. Попробуйте ещё раз.");
          setProfileReady(false);
        }
      })
      .finally(() => window.clearTimeout(slow));

    Promise.all([fetchDoors(), fetchStyles()])
      .then(([nextDoors, nextStyles]) => {
        if (cancelled) return;
        if (nextDoors.length) setDoors(nextDoors);
        if (nextStyles.length) setStyles(nextStyles);
        setOfflineCatalog(false);
      })
      .catch(() => {
        if (!cancelled) setOfflineCatalog(true);
      });

    return () => {
      cancelled = true;
      booksRequest.current++;
      window.clearTimeout(slow);
    };
  }, [initData, demo, attempt, refreshBooks]);

  function retryProfile() {
    setInitData(getInitData());
    setProfileError("");
    setProfileReady(false);
    setMe(null);
    setAttempt(n => n + 1);
  }

  return {
    initData,
    telegramUser,
    demo,
    me,
    setMe,
    doors,
    styles,
    books,
    refreshBooks,
    booksError,
    referrals,
    profileReady,
    profileError,
    retryProfile,
    offlineCatalog,
  };
}
