import { useEffect, useState } from "react";
import { ChevronRight } from "lucide-react";
import { ApiError, request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import { NuiteeSandboxCard } from "./NuiteeSandboxCard";
import "./hotel-checkout.css";

export type HotelCheckout = {
  id: string;
  version: number;
  state: "offers" | "review" | "card_pending" | "submitting" | "confirmed" | "completed";
  stay: { checkin: string; checkout: string; adults: number };
  city?: string | null;
  currency: "HKD";
  options: { number: number; name: string; amount_minor: number }[];
  quote?: { name: string; room: string; refundable_tag: string; amount_minor: number; currency: "HKD" };
  receipt?: { booking_id: string; confirmation: string; paid: boolean };
};

type CheckoutIssue = { code: string; action: "load" | "select" | "status"; number?: number };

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
  const [issue, setIssue] = useState<CheckoutIssue>();
  const [busy, setBusy] = useState(false);
  const [nationality, setNationality] = useState("");
  const [readVersion, setReadVersion] = useState(0);

  useEffect(() => {
    let current = true;
    setIssue(undefined);
    void request<HotelCheckout>(path + "?conversation_id=" + encodeURIComponent(chat))
      .then((next) => { if (current) setView(next); })
      .catch(() => { if (current) setIssue({ code: "CONNECTION_LOST", action: "load" }); });
    return () => { current = false; };
  }, [path, chat, readVersion]);

  async function act(action: "select" | "status", number?: number, nationalityCode?: string) {
    if (!view || busy) return;
    setBusy(true);
    setIssue(undefined);
    try {
      setView(await request<HotelCheckout>(path + "/actions", {
        method: "POST",
        body: JSON.stringify({
          action, number, nationality: nationalityCode, version: view.version, conversation_id: chat,
        }),
      }));
    } catch (error) {
      setIssue({ code: error instanceof ApiError ? error.code : "REQUEST_FAILED", action, number });
    } finally {
      setBusy(false);
    }
  }

  const amount = (minor: number) => formatCurrencyMinor(minor, "HKD");
  const selectable = view?.state === "offers" || view?.state === "review";
  const ordered = view?.options.slice().sort((a, b) => a.amount_minor - b.amount_minor || a.number - b.number);
  const chooseHotel = <div className="hotel-options">{ordered?.map((option) => (
    <button key={option.number} type="button" className="secondary hotel-option" disabled={busy}
      onClick={() => void act("select", option.number)}>
      <span className="hotel-option-name">{option.name}</span>
      <span className="hotel-option-price">{amount(option.amount_minor)}</span>
      <ChevronRight size={16} aria-hidden="true" />
    </button>
  ))}</div>;
  const retryNeedsNationality = issue?.code === "HOTEL_REFRESH_NATIONALITY_REQUIRED";
  const reload = issue?.action === "load" || issue?.code === "HOTEL_REVIEW_CHANGED";
  const issueText = retryNeedsNationality
    ? t("Enter the traveller’s nationality to update this saved quote.", "补充旅客国籍代码，就能更新这张旧报价。")
    : issue?.code === "HOTEL_RATE_UNAVAILABLE"
      ? t("This hotel has no verified test rate right now. You can choose another hotel.", "这家酒店暂时没有可核实的测试报价，可以选其他酒店。")
      : issue?.action === "status"
        ? t("The original hotel order could not be checked yet.", "暂时查不到原测试订单。")
        : reload
          ? t("The card needs a fresh read.", "需要重新读取这张酒店卡片。")
          : t("The final test price could not be verified. You can try this hotel again.", "暂时核实不到测试总价，可以重新核价。");
  return (
    <section className="commerce-order hotel-checkout" aria-label={t("Hotel sandbox checkout", "酒店沙盒预订")}>
      <strong>{t("Nuitée hotel sandbox", "Nuitée 酒店沙盒")}{view?.city && ` · ${view.city}`}</strong>
      {!view && !issue && <p role="status">{t("Loading test options…", "正在读取测试选项…")}</p>}
      {view && <>
        <p>{view.stay.checkin} → {view.stay.checkout} · {t(
          `1 room · ${view.stay.adults} adult(s)`, `1 间房 · ${view.stay.adults} 位成人`,
        )}</p>
        {view.state === "offers" && <>
          <p className="hotel-option-hint">{t(
            "Lowest total first. Select a hotel to verify the price.",
            "按总价从低到高，选中酒店后核实价格。",
          )}</p>
          {chooseHotel}
        </>}
        {view.quote && <>
          <p><strong>{view.quote.name}</strong>{view.quote.room && ` · ${view.quote.room}`}</p>
          <p>{t("Verified test total", "已核实测试总价")} {amount(view.quote.amount_minor)}
            {view.quote.refundable_tag === "NRFN" && ` · ${t("Non-refundable", "不可退款")}`}</p>
          <p>{t("Fictional traveller · Stripe test Visa", "虚构旅客 · Stripe 测试 Visa")}</p>
          {selectable && <details>
            <summary>{t("Other hotel options", "查看其他酒店")}</summary>
            {chooseHotel}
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
      {issue && <div className="hotel-checkout-issue">
        <p role="alert">{issueText}</p>
        {retryNeedsNationality && <label className="hotel-nationality">
          {t("Nationality code", "国籍代码")}
          <input value={nationality} onChange={event => setNationality(event.target.value.toUpperCase())}
            maxLength={2} autoComplete="off" placeholder="CN" />
        </label>}
        <button type="button" className="secondary"
          disabled={busy || (retryNeedsNationality && !/^[A-Z]{2}$/.test(nationality))}
          onClick={() => reload ? setReadVersion(v => v + 1)
            : void act(issue.action === "status" ? "status" : "select", issue.number,
                retryNeedsNationality ? nationality : undefined)}>
          {reload ? t("Reload review", "重新读取卡片") : issue.action === "status"
            ? t("Check original order", "查回原订单") : t("Refresh this price", "重新核价")}
        </button>
      </div>}
    </section>
  );
}
