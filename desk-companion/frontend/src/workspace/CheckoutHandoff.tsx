import { useEffect, useState } from "react";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import { HotelSandboxCheckout } from "./HotelSandboxCheckout";
import {
  getFlightCheckout,
  LiveFlightCheckout,
  type LiveCheckout,
} from "./LiveFlightCheckout";

export interface ReviewOffer {
  source: "air" | "hotel";
  id: string;
  version: number;
  label: string;
  date: string;
  amount_minor: number;
  expires: string;
}
export type Continued = Pick<ReviewOffer, "id" | "source" | "version"> & {
  chat: string;
};

export function PendingCheckout({
  reviews,
  t,
  busy,
  onResume,
}: {
  reviews: ReviewOffer[];
  t: Translate;
  busy: boolean;
  onResume: (item: ReviewOffer) => void;
}) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const next = Math.min(
      ...reviews
        .map((item) => Date.parse(item.expires))
        .filter((ms) => ms > now),
    );
    if (!Number.isFinite(next)) return;
    const timeout = window.setTimeout(
      () => setNow(Date.now()),
      Math.max(100, next - Date.now() + 10),
    );
    return () => window.clearTimeout(timeout);
  }, [now, reviews]);
  const fresh = reviews.filter((item) => Date.parse(item.expires) > now);
  if (!fresh.length) return null;
  return (
    <section className="pending-checkouts">
      <h4>{t("Ready for review", "待你核对")}</h4>
      <p>
        {t(
          "Continue here to move the review from the other device. You will confirm payment separately.",
          "在这里继续后，原设备的确认页将失效。付款需要另外确认。",
        )}
      </p>
      <ul className="purchase-list">
        {fresh.map((review) => (
          <li key={review.source + review.id}>
            <button
              type="button"
              disabled={busy}
              onClick={() => onResume(review)}
            >
              <strong>{review.label}</strong>
              <span>
                {review.source === "hotel"
                  ? t("Test stay", "测试订房")
                  : t("Test flight", "测试机票")}{" "}
                · {review.date}
              </span>
              <b>{formatCurrencyMinor(review.amount_minor, "HKD")}</b>
              <span>{t("Continue here", "在这里继续")} ›</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function ContinuedCheckout({
  item,
  t,
  onReturn,
  onOpenCalendar,
}: {
  item: Continued;
  t: Translate;
  onReturn: () => void;
  onOpenCalendar?: (ref: string, dateHint?: string) => void;
}) {
  const [view, setView] = useState<LiveCheckout>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (item.source !== "air") return;
    let current = true;
    void getFlightCheckout(item.chat, item.id)
      .then((result) => {
        if (current) setView(result);
      })
      .catch(() => {
        if (current) setFailed(true);
      });
    return () => {
      current = false;
    };
  }, [item]);
  return (
    <>
      <button className="text-button" type="button" onClick={onReturn}>
        {t("Back to purchases", "返回订单列表")}
      </button>
      {item.source === "hotel" ? (
        <HotelSandboxCheckout review={item} t={t} />
      ) : view ? (
        <LiveFlightCheckout
          view={view}
          t={t}
          canTestPayment
          onOpenCalendar={onOpenCalendar}
          chat={item.chat}
          onUpdate={(chat, next) => {
            if (chat === item.chat && next.id === item.id)
              setView((old) =>
                !old || (next.version ?? 0) >= (old.version ?? 0) ? next : old,
              );
          }}
        />
      ) : (
        <p role="status">
          {failed
            ? t(
                "Reopen the current order to verify its status.",
                "请回到订单列表核对最新进度。",
              )
            : t("Checking fare…", "正在核对航班…")}
        </p>
      )}
    </>
  );
}
