import { useEffect, useState } from "react";
import { request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import { NuiteeSandboxCard } from "./NuiteeSandboxCard";

export type HotelCheckout = {
  id: string;
  version: number;
  state: "offers" | "review" | "card_pending" | "submitting" | "confirmed" | "completed";
  stay: { checkin: string; checkout: string; adults: number };
  currency: "HKD";
  options: { number: number; name: string; amount_minor: number }[];
  quote?: { name: string; room: string; refundable_tag: string; amount_minor: number; currency: "HKD" };
  receipt?: { booking_id: string; confirmation: string; paid: boolean };
};

export function HotelSandboxCheckout({
  review,
  t,
}: {
  review: { id: string; chat: string };
  t: Translate;
}) {
  const { id, chat } = review;
  const path = "/assistant/hotel-checkouts/" + id;
  const [view, setView] = useState<HotelCheckout>();
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [readVersion, setReadVersion] = useState(0);

  useEffect(() => {
    let current = true;
    setFailed(false);
    void request<HotelCheckout>(path + "?conversation_id=" + encodeURIComponent(chat))
      .then((next) => { if (current) setView(next); })
      .catch(() => { if (current) setFailed(true); });
    return () => { current = false; };
  }, [path, chat, readVersion]);

  async function act(action: "select" | "status", number?: number) {
    if (!view || busy) return;
    setBusy(true);
    setFailed(false);
    try {
      setView(await request<HotelCheckout>(path + "/actions", {
        method: "POST",
        body: JSON.stringify({ action, number, version: view.version, conversation_id: chat }),
      }));
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  const amount = (minor: number) => formatCurrencyMinor(minor, "HKD");
  const selectable = view?.state === "offers" || view?.state === "review";
  const chooseHotel = view?.options.map((option) => (
    <button key={option.number} type="button" className="secondary" disabled={busy}
      onClick={() => void act("select", option.number)}>
      {option.name} · {amount(option.amount_minor)}
    </button>
  ));
  return (
    <section className="commerce-order" aria-label={t("Hotel sandbox checkout", "酒店沙盒预订")}>
      <strong>{t("Nuitée hotel sandbox", "Nuitée 酒店沙盒")}</strong>
      {!view && !failed && <p role="status">{t("Loading test options…", "正在读取测试选项…")}</p>}
      {view && <>
        <p>{view.stay.checkin} → {view.stay.checkout} · {t(
          `1 room · ${view.stay.adults} adult(s)`, `1 间房 · ${view.stay.adults} 位成人`,
        )}</p>
        {view.state === "offers" && <div className="purchase-card-actions">{chooseHotel}</div>}
        {view.quote && <>
          <p><strong>{view.quote.name}</strong>{view.quote.room && ` · ${view.quote.room}`}</p>
          <p>{t("Verified test total", "已核实测试总价")} {amount(view.quote.amount_minor)}
            {view.quote.refundable_tag === "NRFN" && ` · ${t("Non-refundable", "不可退款")}`}</p>
          <p>{t("Fictional traveller · Stripe test Visa", "虚构旅客 · Stripe 测试 Visa")}</p>
          {selectable && <details>
            <summary>{t("Other hotel options", "查看其他酒店")}</summary>
            <div className="purchase-card-actions">{chooseHotel}</div>
          </details>}
          {(view.state === "review" || view.state === "card_pending") && <NuiteeSandboxCard
            kind="hotel" view={view} chat={chat} amount={view.quote.amount_minor} currency={view.currency}
            t={t} onUpdate={(_, next) => setView(next)}
          />}
        </>}
        {view.receipt && <p role="status">
          {view.receipt.paid ? t("Test booking and payment confirmed", "测试订房与付款已确认")
            : t("Test booking confirmed. Payment is being checked.", "测试订房已确认，正在核对付款。")}
          {" · "}{t("Hotel confirmation", "酒店确认码")} {view.receipt.confirmation}
        </p>}
        {view.state === "submitting" && <p role="status">{t("Checking the original hotel order", "正在核查原测试订房")}</p>}
        {["card_pending", "submitting", "confirmed"].includes(view.state) &&
          <button type="button" className="secondary" disabled={busy} onClick={() => void act("status")}>
            {t("Check original hotel order", "查回原酒店订单")}
          </button>}
      </>}
      {failed && <>
        <p role="alert">{t("Check this hotel review again.", "请重新读取这张酒店卡片。")}</p>
        <button type="button" className="secondary" onClick={() => setReadVersion(v => v + 1)}>
          {t("Reload review", "重新读取卡片")}
        </button>
      </>}
    </section>
  );
}
