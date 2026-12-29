import { useCallback, useEffect, useState } from "react";
import { ChevronRight } from "lucide-react";
import { ApiError, request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import { NuiteeSandboxCard } from "./NuiteeSandboxCard";
import "./hotel-checkout.css";

type RoomOffer = {
  name: string;
  withdrawn?: boolean;
  room?: string;
  board?: string;
  refundable_tag?: string;
  amount_minor: number;
};

export type HotelCheckout = {
  id: string;
  version: number;
  state: "offers" | "review" | "card_pending" | "submitting" | "confirmed" | "completed";
  can_retry_test_card?: boolean;
  stay: { checkin: string; checkout: string; adults: number };
  city?: string | null;
  currency: "HKD";
  selected?: number;
  expires?: string;
  unavailable_option?: number;
  reason?: string;
  options: (RoomOffer & { number: number })[];
  quote?: RoomOffer & {
    currency: "HKD";
    previous_minor?: number;
    cancellation_fees?: { at: string; timezone: string; amount_minor: number }[];
  };
  receipt?: { booking_id: string; confirmation: string; paid: boolean };
};

type ReviewAction = "select" | "status" | "change_dates";
type CheckoutIssue = { code: string; action: "load" | ReviewAction; number?: number };

export function HotelSandboxCheckout({
  review,
  t,
  onAlert,
}: {
  review: { id: string; chat: string };
  t: Translate;
  onAlert?: (version: number) => void;
}) {
  const { id, chat } = review;
  const path = "/assistant/hotel-checkouts/" + id;
  const [view, setView] = useState<HotelCheckout>();
  const [issue, setIssue] = useState<CheckoutIssue>();
  const [busy, setBusy] = useState(false);
  const [nationality, setNationality] = useState("");
  const [readVersion, setReadVersion] = useState(0);
  const [expired, setExpired] = useState(false);
  const [checkin, setCheckin] = useState("");
  const [checkout, setCheckout] = useState("");
  const accept = useCallback((next: HotelCheckout, passive = false) => {
    if (next.id !== id) return;
    // A periodic GET sees only the saved state. A status action also reads
    // the original processor. Keep its result until a new check or version.
    setView(current => current && current.id === id &&
      (current.version > next.version || (passive && current.version === next.version))
      ? current : next);
  }, [id]);
  const pending = view && ["card_pending", "submitting", "confirmed"].includes(view.state);

  useEffect(() => {
    const controller = new AbortController();
    let loading = false;
    const read = async (manual: boolean) => {
      if (loading || (!manual && document.hidden)) return;
      loading = true;
      try {
        const next = await request<HotelCheckout>(path + "?conversation_id=" + encodeURIComponent(chat),
          { signal: controller.signal });
        if (!controller.signal.aborted) accept(next, !manual);
      } catch (error) {
        if (!controller.signal.aborted && (manual || (error instanceof ApiError && error.code==="HOTEL_NOT_FOUND")))
          setIssue({ code: error instanceof ApiError ? error.code : "CONNECTION_LOST", action: "load" });
      } finally {
        loading = false;
      }
    };
    const refresh = () => void read(false);
    setIssue(undefined);
    void read(true);
    let interval: number | undefined;
    if (pending) interval = window.setInterval(refresh, 5000);
    const stop = pending ? window.setTimeout(() => window.clearInterval(interval), 180000) : undefined;
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("desk:checkout-change", refresh);
    return () => {
      controller.abort();
      window.clearInterval(interval);
      window.clearTimeout(stop);
      document.removeEventListener("visibilitychange", refresh);
      window.removeEventListener("desk:checkout-change", refresh);
    };
  }, [path, chat, readVersion, pending, accept]);

  useEffect(() => {
    if (!view?.expires || !["review", "card_pending"].includes(view.state)) {
      setExpired(false);
      return;
    }
    const remaining = Date.parse(view.expires) - Date.now();
    setExpired(remaining <= 0);
    if (remaining > 0) {
      const timer = window.setTimeout(() => setExpired(true), remaining);
      return () => window.clearTimeout(timer);
    }
  }, [view?.state, view?.expires]);

  async function act(action: ReviewAction, number?: number, nationalityCode?: string) {
    if (!view || busy) return;
    setBusy(true);
    setIssue(undefined);
    try {
      accept(await request<HotelCheckout>(path + "/actions", {
        method: "POST",
        body: JSON.stringify({
          action, number, nationality: nationalityCode, version: view.version, conversation_id: chat,
          ...(action === "change_dates" ? {checkin, checkout} : {}),
        }),
      }));
    } catch (error) {
      if (error instanceof ApiError && error.code === "HOTEL_REVIEW_CHANGED") {
        setReadVersion(v => v + 1);
      } else {
        setIssue({ code: error instanceof ApiError ? error.code : "REQUEST_FAILED", action, number });
      }
    } finally {
      setBusy(false);
    }
  }

  const amount = (minor: number) => formatCurrencyMinor(minor, "HKD");
  const selectable = view?.state === "offers" || view?.state === "review";
  const options = view?.options ?? [];
  const singleProperty = options.length > 1 && options.every(item => item.name === options[0].name && item.room);
  const unavailable = options.find(option => option.number === view?.unavailable_option);
  const policy = (tag?: string) => tag === "NRFN" ? t("Non-refundable", "不可退款")
    : tag === "RFN" ? t("Refundable under conditions", "可按条款退款") : undefined;
  const board = (value?: string) => value === "Room Only" ? t("Room only", "仅住宿") : value;
  const chooseHotel = <div className="hotel-options">{options.map((option, index) => (
    <button key={option.number} type="button" className="secondary hotel-option" disabled={busy || option.withdrawn || option === unavailable}
      onClick={() => void act("select", option.number)}>
      <span className="hotel-option-name">
        {index + 1}. {singleProperty ? option.room : option.name}
        <small>{[!singleProperty && option.room, board(option.board), policy(option.refundable_tag)].filter(Boolean).join(" · ")}</small>
      </span>
      <span className="hotel-option-price">{option.withdrawn || option === unavailable ? t("Unavailable", "已失效") : amount(option.amount_minor)}</span>
      <ChevronRight size={16} aria-hidden="true" />
    </button>
  ))}</div>;
  if (issue?.code === "HOTEL_NOT_FOUND") return <p role="status">{t(
    "This review has moved or closed. Check purchase history for its current status.",
    "这张确认页已转移或关闭，请在购买记录里查看最新状态。")}</p>;
  const retryNeedsNationality = issue?.code === "HOTEL_REFRESH_NATIONALITY_REQUIRED";
  const reload = issue?.action === "load";
  const issueText = retryNeedsNationality
    ? t("Enter the traveller’s nationality to update this saved quote.", "补充旅客国籍代码，就能更新这张旧报价。")
    : issue?.code === "HOTEL_INVALID_DATES"
      ? t("Choose a future stay of 1 to 30 nights.", "请重新选择日期，入住 1 至 30 晚。")
    : issue?.code === "HOTEL_RATE_UNAVAILABLE"
      ? t("No available rate for these dates. Try different dates.", "新日期暂时没有可订报价，请换个日期。")
      : issue?.action === "status"
        ? t("The original hotel order could not be checked yet.", "暂时查不到原测试订单。")
        : reload
          ? t("The card needs a fresh read.", "需要重新读取这张酒店卡片。")
          : t("The final test price could not be verified. You can try this hotel again.", "暂时核实不到测试总价，可以重新核价。");
  return (
    <section className="commerce-order hotel-checkout" aria-label={t("Hotel sandbox checkout", "酒店沙盒预订")}
      data-quote-list={view?.state === "offers" && !unavailable && !issue}>
      <strong>{t("Nuitée hotel sandbox", "Nuitée 酒店沙盒")}{view?.city && ` · ${view.city}`}</strong>
      {!view && !issue && <p role="status">{t("Loading test options…", "正在读取测试选项…")}</p>}
      {view && <>
        <p className="hotel-stay">
          <span>{view.stay.checkin} → {view.stay.checkout}</span>
          <span>{t(`1 room · ${view.stay.adults} ${view.stay.adults === 1 ? "adult" : "adults"}`,
            `1 间房 · ${view.stay.adults} 位成人`)}</span>
        </p>
        {view.state === "offers" && <>
          {view.reason === "unpaid_review_closed" && <p role="status">{t(
            "The previous test payment did not complete. Choose a rate for a fresh review.",
            "原测试付款未完成，选一个房型即可重新核价。")}</p>}
          {singleProperty && <strong>{options[0].name}</strong>}
          <p className="hotel-option-hint">{t(
            "Full stay totals, lowest first. Say an option number or select a rate.",
            "按全程总价从低到高排列。可以说「选第一项」或点选核价。",
          )}</p>
          {chooseHotel}
          {unavailable && <div className="hotel-recovery">
            <p role="status">{t("This rate is no longer available. Check other dates for the same hotel.",
              "这项报价已失效。可以保留这家酒店和入住人数，换日期查价。")}</p>
            <form onSubmit={event => { event.preventDefault(); void act("change_dates", unavailable.number); }}>
              <label>{t("Check-in", "入住")}<input type="date" required value={checkin}
                onChange={event => setCheckin(event.target.value)} /></label>
              <label>{t("Check-out", "退房")}<input type="date" required value={checkout}
                min={checkin} onChange={event => setCheckout(event.target.value)} /></label>
              <button type="submit" className="secondary" disabled={busy || !checkin || checkout <= checkin}>
                {t("Check new dates", "查询新日期")}
              </button>
            </form>
            <button type="button" className="text-button" disabled={busy} onClick={() => void act("select", unavailable.number)}>
              {t("Recheck original dates", "重查原日期")}
            </button>
          </div>}
        </>}
        {view.quote && <>
          <p><strong>{view.quote.name}</strong>{view.quote.room && ` · ${view.quote.room}`}</p>
          {view.quote.previous_minor != null && view.state === "review" && <p role="status">{t(
            `The original offer was ${amount(view.quote.previous_minor)}. Review the new price before confirming.`,
            `原报价为 ${amount(view.quote.previous_minor)}，请核对更新后的价格。`,
          )}</p>}
          <p>{expired ? t("Previous test total", "上次核价") : t("Verified test total", "已核实测试总价")} {amount(view.quote.amount_minor)}
            {view.quote.board && ` · ${board(view.quote.board)}`}
            {policy(view.quote.refundable_tag) && ` · ${policy(view.quote.refundable_tag)}`}</p>
          {view.quote.cancellation_fees?.map((fee, index) => <p className="hotel-option-hint" key={index}>
            {t("Cancellation fee from", "取消费生效时间")} {fee.at.replace("T", " ")} {fee.timezone} · {amount(fee.amount_minor)}
          </p>)}
          <p>{t("Fictional traveller · Stripe test Visa", "虚构旅客 · Stripe 测试 Visa")}</p>
          {view.state === "review" && view.selected && view.quote.room && onAlert && (
            <button type="button" className="text-button" disabled={busy} onClick={() => onAlert(view.version)}>
              {t("Watch this room rate", "关注这个房型的价格")}
            </button>
          )}
          {selectable && options.length > 1 && <details>
            <summary>{t("Other options", "查看其他选项")}</summary>
            {chooseHotel}
          </details>}
          {expired && view.state === "review" && view.selected ? <>
            <p role="status">{t("This rate expired. Recheck the same stay for a new total.", "房价已过期，可以按原酒店和日期重新核价。")}</p>
            <button type="button" className="primary" disabled={busy} onClick={() => void act("select", view.selected)}>
              {t("Recheck this hotel", "重新核价")}
            </button>
          </> : expired && view.state === "card_pending" ? <p role="status">{t(
            "This rate expired. Check the original payment before trying again.",
            "报价已过期，请先查回原测试付款状态。")}</p> :
          (view.state === "review" || view.state === "card_pending") && <NuiteeSandboxCard
            kind="hotel" view={view} chat={chat} amount={view.quote.amount_minor} currency={view.currency}
            t={t} disabled={busy} onUpdate={(_, next) => accept(next)} onRecover={async () => {
              try {
                accept(await request<HotelCheckout>(path + "?conversation_id=" + encodeURIComponent(chat)));
              } catch (error) {
                if (error instanceof ApiError && error.code === "HOTEL_NOT_FOUND")
                  setIssue({ code: error.code, action: "load" });
                throw error;
              }
            }}
          />}
        </>}
        {view.receipt && <p role="status">
          {view.receipt.paid ? t("Test booking and payment confirmed", "测试订房与付款已确认")
            : t("Test booking confirmed. Payment is being checked.", "测试订房已确认，正在核对付款。")}
          {" · "}{t("Hotel confirmation", "酒店确认码")} {view.receipt.confirmation}
        </p>}
        {view.state === "submitting" && <p role="status">{t("Checking the original hotel order", "正在核查原测试订房")}</p>}
        {pending &&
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
        {issue.action !== "change_dates" && <button type="button" className="secondary"
          disabled={busy || (retryNeedsNationality && !/^[A-Z]{2}$/.test(nationality))}
          onClick={() => reload ? setReadVersion(v => v + 1)
            : void act(issue.action === "status" ? "status" : "select", issue.number,
                retryNeedsNationality ? nationality : undefined)}>
          {reload ? t("Reload review", "重新读取卡片") : issue.action === "status"
            ? t("Check original order", "查回原订单") : t("Refresh this price", "重新核价")}
        </button>}
      </div>}
    </section>
  );
}
