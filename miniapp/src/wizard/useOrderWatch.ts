import { useEffect, type Dispatch, type SetStateAction } from "react";
import { fetchMe, getOrder, type Me, type Order } from "../api/api";

export function useOrderWatch(
  order: Order | null,
  setOrder: Dispatch<SetStateAction<Order | null>>,
  initData: string,
  looksPending: boolean,
  setMe: Dispatch<SetStateAction<Me | null>>,
) {
  useEffect(() => {
    if (!order?.id || order.status === "done" || order.status === "failed") return;
    let cancelled = false;
    async function poll() {
      try {
        const next = await getOrder(id, initData);
        if (cancelled) return;
        setOrder(next);
        if (next.status === "done" || next.status === "failed") return;
      } catch {
        /* retry */
      }
      if (!cancelled) timer = window.setTimeout(poll, 2500);
    }
    const id = order.id;
    let timer = window.setTimeout(poll, 2500);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [order?.id, order?.status, initData, setOrder]);

  useEffect(() => {
    if (!initData || !looksPending) return;
    const timer = setInterval(() => {
      fetchMe(initData)
        .then(setMe)
        .catch(() => undefined);
    }, 3000);
    return () => clearInterval(timer);
  }, [initData, looksPending, setMe]);

  useEffect(() => {
    if (!initData || (order?.status !== "done" && order?.status !== "failed")) return;
    let cancelled = false;
    fetchMe(initData)
      .then(profile => { if (!cancelled) setMe(profile); })
      .catch(() => undefined);
    return () => { cancelled = true; };
  }, [order?.status, initData, setMe]);
}
