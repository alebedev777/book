import { useEffect, type Dispatch, type SetStateAction } from "react";
import { fetchMe, getOrder, type Me, type Order } from "./api";

export function useOrderWatch(
  order: Order | null,
  setOrder: Dispatch<SetStateAction<Order | null>>,
  initData: string,
  looksPending: boolean,
  setMe: Dispatch<SetStateAction<Me | null>>,
) {
  useEffect(() => {
    if (!order?.id || order.status === "done" || order.status === "failed") return;
    const timer = setInterval(async () => {
      try {
        const next = await getOrder(order.id, initData);
        setOrder(next);
        if (next.status === "done" || next.status === "failed") clearInterval(timer);
      } catch {
        /* retry */
      }
    }, 2500);
    return () => clearInterval(timer);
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
    fetchMe(initData)
      .then(setMe)
      .catch(() => undefined);
  }, [order?.status, initData, setMe]);
}
