import { useEffect, useMemo, useState } from "react";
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
import { explain } from "./wizard";

const PROFILE_WAIT_MS = 2200;
const PROFILE_TIMEOUT_MS = 2500;

export function useBookSession(onNeedCreate: () => void) {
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
  const [profileLoaded, setProfileLoaded] = useState(false);
  const [offlineCatalog, setOfflineCatalog] = useState(false);

  useEffect(() => {
    ready();
    const fresh = getInitData();
    if (fresh) setInitData(fresh);
    const unbindViewport = bindViewport();
    if (demo) {
      setMe(demoProfile());
      setBooks(DEMO_BOOKS);
      setReferrals(DEMO_REFERRALS);
      setProfileLoaded(true);
      setProfileReady(true);
      return () => unbindViewport();
    }

    let cancelled = false;
    fetchBooks(initData)
      .then((next) => {
        if (!cancelled) setBooks(next);
      })
      .catch((reason) => {
        if (cancelled) return;
        setBooks([]);
        setBooksError(explain(reason));
      });
    fetchReferrals(initData)
      .then((next) => {
        if (!cancelled) setReferrals(next);
      })
      .catch(() => {
        if (!cancelled) setReferrals({ count: 0, bonus_books: 3, invited: [] });
      });

    const started = performance.now();
    let timer = 0;
    const reveal = () => {
      const wait = Math.max(0, PROFILE_WAIT_MS - (performance.now() - started));
      timer = window.setTimeout(() => {
        if (!cancelled) setProfileReady(true);
      }, wait);
    };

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

    if (!initData) {
      onNeedCreate();
      timer = window.setTimeout(() => {
        if (cancelled) return;
        setProfileLoaded(true);
        setProfileReady(true);
      }, PROFILE_WAIT_MS);
      return () => {
        cancelled = true;
        window.clearTimeout(timer);
        unbindViewport();
      };
    }

    const profileTask = Promise.race([
      fetchMe(initData),
      new Promise<never>((_, reject) => {
        window.setTimeout(() => reject(new Error("timeout")), PROFILE_TIMEOUT_MS);
      }),
    ]);
    profileTask
      .then((profile) => {
        if (cancelled) return;
        setMe(profile);
        setProfileLoaded(true);
      })
      .catch(() => {
        if (cancelled) return;
        setOfflineCatalog(true);
        setProfileLoaded(true);
        onNeedCreate();
      })
      .finally(() => {
        if (!cancelled) reveal();
      });

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      unbindViewport();
    };
  }, [initData, demo, onNeedCreate]);

  return {
    initData,
    telegramUser,
    demo,
    me,
    setMe,
    doors,
    styles,
    books,
    setBooks,
    booksError,
    referrals,
    profileReady,
    profileLoaded,
    offlineCatalog,
  };
}