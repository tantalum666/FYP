import freshQuote from "../../../backend/desk/data/fresh-flight-quote.json" with { type: "json" };
import { useEffect, useRef, useState } from "react";
import "./live-flight-checkout.css";
import { NuiteeSandboxCard } from "./NuiteeSandboxCard";
import { fareRule, IssuedTestTicket } from "./IssuedTestTicket";
import { FareComparison, type ComparedFares, type FareMetric } from "./FareComparison";
import { FlightCancellation, type Cancellation, type CalendarCleanup } from "./FlightCancellation";
import { MarketFareOption } from "./MarketFareOption";
import type { ItineraryCalendar } from "./TicketCalendar";
import { LiveFlightPassengerForm } from "./LiveFlightPassengerForm";
import { ApiError, request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor as currency } from "./commercePresentation";

export type LiveLeg = {
  origin: string;
  destination: string;
  departs?: string;
  arrives?: string;
  flight?: string;
};
type Trip = {
  origin: string;
  destination: string;
  departure: string;
  return_date?: string;
  adults: number;
  checked_bag_kg: number;
  nonstop?: boolean;
};
type Published = {
  label: string;
  request: Trip;
  currency: string;
  listed_minor: number;
};
type Source = Published & {
  url: string;
  bags: number | null;
  bag_kg: number | null;
  outbound: LiveLeg[];
  inbound: LiveLeg[];
};
type Option = {
  number: number;
  outbound: LiveLeg[];
  inbound: LiveLeg[];
  fare_minor: number | null;
  total_minor: number | null;
  currency: string;
  checked_bags: number | null;
  checked_bag_kg: number | null;
  passenger_count?: number;
  payable: boolean;
  reason?: string;
  booking_url?: string;
  fare_conditions?: { refundable?: string; changeable?: string };
  conditions_source?: string;
};

type FareDisplay = Pick<Option, "outbound" | "inbound" | "fare_minor" | "total_minor" | "currency" | "checked_bags" | "checked_bag_kg" | "fare_conditions">;

function quoteLabel(option: FareDisplay, t: Translate) {
  if (option.total_minor != null) return currency(option.total_minor, option.currency);
  if (option.fare_minor == null) return t("Total unverified", "总价待核实");
  const fare = currency(option.fare_minor, option.currency);
  return t(`Fare ${fare} · total pending`, `票价 ${fare} · 总价待核实`);
}
export type LiveCheckout = {
  id?: string;
  opened_at?: string;
  version?: number;
  state: string;
  provider?: "letsfg" | "nuitee_sandbox" | "nuitee_production";
  settlement?: "agency_sandbox";
  authorization_only?: boolean;
  test_travellers?: string[];
  itinerary_calendar?: ItineraryCalendar;
  fare_comparison?: ComparedFares;
  cancellation?: Cancellation;
  calendar_cleanup?: CalendarCleanup;
  refund_estimate?: { currency: string; refund_minor: number | null; penalty_minor: number | null; destination?:string;
    as_of: string; expires: string; confidence: string; expired: boolean };
  connected?: boolean;
  test_search_available?: boolean;
  payment_unavailable?: boolean;
  source?: Source;
  market?: Omit<Trip, "origin" | "destination"> & { origin: string[]; destination: string[] };
  routes?: { origin: string; destination: string; state: string; reason?: string }[];
  sources?: (Published & { proposal_id: string })[];
  choices?: Option[];
  selected?: number;
  revised_terms?: FareDisplay;
  reason?: string;
  required_fields?: string[];
  seller_check?: {
    seller?: string;
    status?: string;
    page_total_minor?: number;
    page_weight_kg?: number;
    observed_at?: string;
  };
  alternatives_checked?: number | null;
  checked_sellers?: string[];
  receipt?: {
    pnr?: string;
    ticket_numbers?: string[];
    ticket_holders?: {name: string; ticket_number: string}[];
    processor_status?: string;
    last_verified?: boolean;
    held_minor?: number;
    supplier_settled_minor?: number; charged_minor?: number;
    currency?: string;
    reason?: string;
    action_url?: string;
  };
};
export type LiveCheckoutReply = {
  conversation_id: string;
  live_flight_checkout: LiveCheckout;
};
const root = "/assistant/flight-checkouts";
const dates = (r: Trip) =>
  [r.departure, r.return_date].filter(Boolean).join(" / ");
const flights = (legs: LiveLeg[]) =>
  legs
    .map((s) => s.flight)
    .filter(Boolean)
    .join(" / ");
export const startsFlightCheckout = (text: string) =>
  /(?:买|買|购|購|订|訂).{0,16}(?:机票|機票|航班)|\b(?:buy|book|purchase)\b.{0,30}\b(?:flight|ticket|fare|itinerary|one)\b/i.test(
    text,
  );
export function selectFlightSource(
  chat: string | undefined,
  task: string | undefined,
  source: { proposal_id?: string; job_id?: string },
) {
  return request<LiveCheckoutReply>(`${root}/source`, {
    method: "POST",
    body: JSON.stringify({ conversation_id: chat, task_id: task, ...source }),
  });
}
export function getFlightCheckout(chat: string, id: string) {
  return request<LiveCheckout>(
    `${root}/${id}?conversation_id=${encodeURIComponent(chat)}`,
  );
}

function action(
  view: LiveCheckout,
  chat: string,
  name: string,
  number?: number,
  preference?: { preference_pick: boolean; nonstop_only: boolean },
) {
  return request<LiveCheckout>(`${root}/${view.id}/actions`, {
    method: "POST",
    body: JSON.stringify({
      conversation_id: chat,
      version: view.version,
      action: name,
      ...preference,
      ...(["verify_seller", "verify_original"].includes(name)
        ? { share_seller_page: true }
        : {}),
      number,
    }),
  });
}

export function LiveFlightCheckout({
  view,
  chat,
  t,
  onUpdate,
  onSource,
  onOpenCalendar,
  onPriceWatch,
  canTestPayment,
}: {
  view: LiveCheckout;
  chat: string;
  t: Translate;
  onUpdate: (chat: string, view: LiveCheckout) => void;
  onSource?: (id: string) => Promise<void>;
  onOpenCalendar?: (ref: string, dateHint?: string) => void;
  onPriceWatch?: (id:string)=>void;
  canTestPayment?: boolean;
}) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [authUrl, setAuthUrl] = useState("");
  const alive = useRef(true),
    current = useRef(view),
    inFlight = useRef(false);
  current.current = view;
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  const [closedReview, setClosedReview] = useState<string>();
  const [unverifiedPurchase, setUnverifiedPurchase] = useState(false);
  const reload = async () => {
    if (!view.id) return;
    const next = await getFlightCheckout(chat, view.id);
    if (!alive.current) return;
    onUpdate(chat, next);
    setUnverifiedPurchase(false);
  };
  async function run(job: () => Promise<void>) {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError("");
    try {
      await job();
    } catch (e) {
      if (alive.current) {
        const code = e instanceof ApiError ? e.code : "";
        if (code==="LIVE_FLIGHT_NOT_FOUND") setClosedReview(view.id);
        setError(
          code === "FLIGHT_PASSENGER_DETAILS_REQUIRED" ||
            code === "VALIDATION_FAILED"
            ? t(
                "Check the passenger and contact fields.",
                "请核对乘客和联系方式。",
              )
            : code === "PRICE_WATCH_PURCHASE_STARTED"
              ? t("A booking from this price alert was already submitted. Check the original receipt.","这次到价提醒已提交过一笔预订，请在购买记录查看原单。")
            : code === "FLIGHT_SEARCH_UPDATING"
              ? t("This price is still updating. Check the current card.", "这班票价还在核对，请稍候。")
            : code === "SHOP_TEST_ENROLMENT_EXPIRED"
              ? t("The test merchant’s Stripe access expired. No ticket was booked or charged.",
                  "测试商户的 Stripe 授权已到期。这次没有订票，也没有扣款。")
            : code === "FLIGHT_TEST_MERCHANT_CHANGED" || code === "FLIGHT_TEST_MERCHANT_UNAVAILABLE"
              ? t("The test merchant could not be verified. Nothing was submitted. Recheck the original fare.",
                  "暂时无法核实测试商户，尚未提交订单。可以重新核对原票价。")
            : code === "FLIGHT_LIVE_REVIEW_CHANGED"
              ? t(
                  "The review changed. Check the current terms.",
                  "这份确认已更新，请核对当前条款。",
                )
              : t(
                  "I couldn’t verify the result. Reopen this review to check the original record.",
                  "暂未核实结果，请重新查看这份确认。",
                ),
        );
        if (view.id) await reload().catch(() => {});
      }
    } finally {
      inFlight.current = false;
      if (alive.current) setBusy(false);
    }
  }
  const compare = (metric: FareMetric, pick: boolean, nonstop: boolean) => run(async () => {
    const next=await action(view,chat,"fare_"+metric,undefined,{preference_pick:pick,nonstop_only:nonstop});
    if (alive.current) onUpdate(chat,next);
  });
  const act = (name: string, n?: number) =>
    run(async () => {
      const next = await action(view, chat, name, n);
      if (alive.current) onUpdate(chat, next);
    });
  const marketSearch = !!view.market;
  useEffect(() => {
    if (!view.id) return;
    let valid = true,
      pending = false;
    const refresh = async () => {
      if (!valid || pending || inFlight.current || document.hidden || current.current.authorization_only) return;
      pending = true;
      const prior = current.current;
      try {
        const observeAgency = prior.settlement === "agency_sandbox" && prior.state !== "searching";
        const next = !observeAgency && ["searching", "held", "processing", "card_pending", "paid_pending_ticket", "ticketed_payment_pending", "uncertain"].includes(prior.state)
          ? await action(prior, chat, "status")
          : await getFlightCheckout(chat, prior.id!);
        if (valid && current.current === prior &&
            (next.version !== prior.version || next.state !== prior.state || next.connected !== prior.connected ||
             next.refund_estimate?.expired !== prior.refund_estimate?.expired ||
             JSON.stringify(next.itinerary_calendar) !== JSON.stringify(prior.itinerary_calendar))) onUpdate(chat, next);
      } catch (error) {
        if (valid && error instanceof ApiError && error.code === "LIVE_FLIGHT_NOT_FOUND")
          setClosedReview(prior.id);
      } finally {
        pending = false;
      }
    };
    const agencyPending = view.settlement === "agency_sandbox" && ["processing","uncertain","ticketed_payment_pending","paid_pending_ticket","air_cancel_pending","air_refund_pending"].includes(view.state);
    const delay = agencyPending || (marketSearch && view.state === "searching") ? 2000 : 5000;
    const timer = agencyPending || [
      "waiting_source",
      "seller_verification",
      "searching",
      "held",
      "processing",
    ].includes(view.state)
      ? window.setInterval(() => void refresh(), delay)
      : undefined;
    window.addEventListener("focus", refresh);
    window.addEventListener("desk:checkout-change", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      valid = false;
      if (timer !== undefined) window.clearInterval(timer);
      window.removeEventListener("focus", refresh);
      window.removeEventListener("desk:checkout-change", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [chat, view.id, view.state, view.settlement, marketSearch, onUpdate]);
  if (closedReview && closedReview === view.id) return <p role="status">{t(
    "This review has moved or closed. Check purchase history for its current status.",
    "这张确认页已转移或关闭，请在购买记录里查看最新状态。")}</p>;
  const src = view.source,
    selected = view.choices?.find((o) => o.number === view.selected),
    receipt = view.receipt;
  const isNuitee = view.provider === "nuitee_sandbox";
  const production = view.provider === "nuitee_production";
  const agency = isNuitee && view.settlement === "agency_sandbox";
  const displayFare = view.revised_terms ?? selected;
  const choices = view.choices ?? [];
  const visibleChoices = view.market ? Math.max(3, view.routes?.filter(r => r.state === "offers").length ?? 0) : choices.length;
  const routeReady = (offer: Option) => !view.routes?.some(route =>
    route.origin === offer.outbound[0]?.origin &&
    route.destination === offer.outbound.at(-1)?.destination &&
    route.state !== "offers");
  const optionButton = (o: Option) => view.market ? (
    <MarketFareOption key={o.number} offer={o} price={quoteLabel(o,t)} t={t} disabled={busy || !routeReady(o)} select={() => void act("select",o.number)} />
  ) : (
    <button className="secondary" type="button" key={o.number} disabled={busy}
      onClick={() => void act("select", o.number)}>
      {flights(o.outbound)}{o.inbound.length ? ` / ${flights(o.inbound)}` : ""} · {quoteLabel(o, t)}
    </button>
  );
  const inspected = view.checked_sellers ?? [];
  const verificationSeller =
    selected?.booking_url && !inspected.includes("LetsFG")
      ? "LetsFG"
      : "Kiwi.com";
  const canInspect = !isNuitee && !inspected.includes(verificationSeller) && (!view.market || verificationSeller === "LetsFG");
  const passport = !!view.required_fields?.some((k) =>
    k.startsWith("passport_"),
  );
  function connect() {
    const popup = window.open("about:blank", "_blank");
    if (popup) popup.opener = null;
    void run(async () => {
      try {
        const res = await request<{ url: string }>("/apps/letsfg/connect", {
          method: "POST",
          body: "{}",
        });
        const url = new URL(res.url);
        if (
          url.protocol !== "https:" ||
          (url.hostname !== "letsfg.co" && !url.hostname.endsWith(".letsfg.co"))
        )
          throw Error("oauth");
        if (popup) popup.location.href = url.href;
        else setAuthUrl(url.href);
      } catch (e) {
        popup?.close();
        throw e;
      }
    });
  }
  const sourceLink = src?.url && (
    <a href={src.url} target="_blank" rel="noopener noreferrer">
      {view.market ? t("Open LetsFG offer", "打开 LetsFG 报价") : t("Open original Kiwi offer", "打开 Kiwi 原报价")}
    </a>
  );
  if (view.cancellation) return <FlightCancellation value={view.cancellation} t={t} charge={receipt?.charged_minor}
    currency={receipt?.currency ?? "HKD"} count={receipt?.ticket_numbers?.length ?? 0}
    busy={busy} error={error} check={()=>void act("status")} calendar={view.calendar_cleanup}
    removeCalendar={token=>void run(async()=>{
      const next=await request<LiveCheckout>(`${root}/${view.id}/cancelled-calendar`,{method:"POST",
        body:JSON.stringify({conversation_id:chat,version:view.version,token})});
      if(alive.current)onUpdate(chat,next);
    })}/>;
  if (agency && view.state === "completed" && selected && receipt?.ticket_numbers?.length &&
      receipt.pnr && receipt.charged_minor != null && !receipt.last_verified) {
    return <IssuedTestTicket fare={selected} receipt={receipt} estimate={view.refund_estimate} t={t} busy={busy}
      check={() => void act("status")} quoteRefund={() => void act("refund_quote")} error={error}
      cancelTickets={()=>void run(async()=>{
        const estimate=view.refund_estimate;
        if(!estimate || estimate.expired || estimate.refund_minor==null || estimate.penalty_minor==null)return;
        const next=await request<LiveCheckout>(`${root}/${view.id}/agency-test-cancellation`,{method:"POST",
          body:JSON.stringify({conversation_id:chat,version:view.version,expires:estimate.expires,currency:estimate.currency,
            refund_minor:estimate.refund_minor,penalty_minor:estimate.penalty_minor,
            confirm_cancel_all_test_tickets:true,accept_possible_zero_refund:true})});
        if(alive.current){
          onUpdate(chat,next);
          if(!next.cancellation)setError(t("The cancellation estimate changed. Review the updated terms.","退票估价已更新，请核对最新条款。"));
        }
      })}
      calendar={view.itinerary_calendar} previewCalendar={() => void act("calendar_preview")}
      saveCalendar={() => void act("calendar_save")} onOpenCalendar={onOpenCalendar} />;
  }
  if (view.state === "retired_supplier") {
    const origin = view.market?.origin.join(" / ") ?? src?.request?.origin;
    const destination = view.market?.destination.join(" / ") ?? src?.request?.destination;
    return <section className="commerce-order live-flight-checkout" aria-label={t("Archived flight", "已归档的航班")}>
      {origin && destination && <strong>{origin} → {destination}</strong>}
      <p>{t("This LetsFG fare is archived. Ask for the route and dates again to search with Nuitée.",
        "这张 LetsFG 报价已归档。告诉 Alice 出发地、目的地和日期，就可以用 Nuitée 重查。")}</p>
      {receipt?.pnr && <p>{t("Original booking reference", "原订座编号")} {receipt.pnr}</p>}
    </section>;
  }
  return (
    <section
      className="commerce-order live-flight-checkout"
      data-quote-list={!!choices.length && !view.fare_comparison && ["searching", "offers"].includes(view.state)}
      aria-label={isNuitee ? t("Nuitée test flight", "Nuitée 测试机票") : view.state === "no_source"
        ? t("Flight search", "航班查询") : t("Real flight purchase", "真实机票购买")}
    >
      {["no_source", "source_unavailable", "source_changed"].includes(view.state) && (
        <p>{t(freshQuote.en, freshQuote.zh)}</p>
      )}
      {view.market && (
        <header>
          <span>{isNuitee ? t("Nuitée Connect · Test flights", "Nuitée Connect · 测试航班")
            : production && !view.connected ? t("Nuitée · Flight search", "Nuitée · 航班查询")
            : production ? t("Nuitée Connect · Live fares", "Nuitée Connect · 实时报价")
            : t("LetsFG · Live fares", "LetsFG · 实时报价")} · </span>
          <strong className="flight-route">{view.market.origin.join(" / ")} → {view.market.destination.join(" / ")}</strong>
          <p>{[view.market.departure, view.market.return_date].filter(Boolean).join(" / ")} ·{" "}
            <span className="flight-party">{t(
              `${view.market.adults} ${view.market.adults === 1 ? "adult" : "adults"}`, `${view.market.adults} 名成人`,
            )}</span>
            {view.market.checked_bag_kg > 0 && t(` · ${view.market.checked_bag_kg} kg checked per adult requested`, ` · 每人需托运 ${view.market.checked_bag_kg} 公斤`)}</p>
          {view.state === "offers" && <small>{t("Departure and arrival times are local to each airport.", "起降时间均为机场当地时间。")}</small>}
        </header>
      )}
      {view.market && !isNuitee && (view.test_search_available ?? canTestPayment) && ["source","searching","offers","market_empty","review","quote_verified","seller_only","seller_verification"].includes(view.state) && (
        <p>{t('Say “use the sandbox” to check test fares for this trip.', '说「走一遍测试」可按这个行程查测试航班。')}</p>
      )}
      {src && !view.market && (
        <>
          <strong>
            {src.request.origin} → {src.request.destination}
            {src.request.return_date ? ` → ${src.request.origin}` : ""}
          </strong>
          <p>
            {dates(src.request)} ·{" "}
            {t(
              `${src.request.adults} ${src.request.adults === 1 ? "adult" : "adults"}`,
              `${src.request.adults} 名成人`,
            )}
          </p>
          <p>
            {src.label} · Kiwi.com {currency(src.listed_minor, src.currency)}{" "}
            {t("listed", "原报价")}
          </p>
          <p>
            {t(
              `Required checked baggage: ${src.bags ?? "?"} ${src.bags === 1 ? "bag" : "bags"}, ${src.request.checked_bag_kg} kg per adult.`,
              `所需托运行李：${src.bags ?? "待核实"} 件，每人 ${src.request.checked_bag_kg} 公斤。`,
            )}
          </p>
        </>
      )}
      {src && !view.market &&
        view.state === "source" &&
        src.request.checked_bag_kg > 0 &&
        src.bag_kg == null && (
          <p>
            {t(
              "Kiwi has not verified the checked weight or final charge.",
              "Kiwi 原报价尚未核实托运重量和最终扣款。",
            )}
          </p>
        )}
      {view.state === "choose_source" && (
        <p>
          {t(
            "Which original Kiwi fare should I recheck?",
            "请选择你刚才看到的 Kiwi 原报价。",
          )}
        </p>
      )}
      {view.state === "choose_source" &&
        view.sources?.map((s) => (
          <button
            type="button"
            className="secondary"
            key={s.proposal_id}
            disabled={!onSource || busy}
            onClick={() => { if (onSource) void run(() => onSource(s.proposal_id)); }}
          >
            {s.label} · {dates(s.request)} ·{" "}
            {currency(s.listed_minor, s.currency)}
          </button>
        ))}
      {["waiting_source", "searching"].includes(view.state) && (
        <p role="status">
          {view.market && choices.length
            ? t("Showing early fares. More options and final prices are still updating.", "先显示已查到的票价，其他航班和最终价格还在核对。")
            : view.market
              ? isNuitee
                ? t("Checking Nuitée test fares…", "正在查询 Nuitée 测试票价…")
                : t("Checking live fares…", "正在查实时票价…")
              : t("Checking the original itinerary…", "正在核对原行程…")}
        </p>
      )}
      {view.state === "source" && (
        <>
          {!view.market && <p>
            {t(
              "LetsFG will recheck this exact itinerary as a different seller.",
              "LetsFG 是另一家卖方，会按原行程重新核价。",
            )}
          </p>}
          {production && !view.connected ? <p role="status">{t(
            "Live fares aren't connected. Your trip details are here. Nothing was booked or charged.",
            "实时票价还没接通。已保留这次行程，没有订票或扣款。",
          )}</p> : isNuitee && !view.connected ? <p role="status">{t("Test fares aren't connected. Nothing was booked.", "测试票价还没接通，没有订票。")}</p> : view.connected ? (
            <button
              type="button"
              className="primary"
              disabled={busy}
              onClick={() => void act("search")}
            >
              {isNuitee ? t("Recheck sandbox fare", "重查沙盒总价")
                : production ? t("Check Nuitée fares", "查 Nuitée 票价") : t("Check LetsFG fare", "核对 LetsFG 总价")}
            </button>
          ) : (
            <button
              type="button"
              className="primary"
              disabled={busy}
              onClick={connect}
            >
              {t("Connect LetsFG for checkout", "连接 LetsFG 购票")}
            </button>
          )}
        </>
      )}
      {view.state === "source" &&
        !view.connected &&
        src && !view.market &&
        !inspected.includes("Kiwi.com") && (
          <>
            <p>
              {t(
                "You can first let Alice’s cloud browser read the original Kiwi listing to verify baggage and all mandatory fees for both flights. Only the public page and itinerary are shared.",
                "也可先允许 Alice 的云端浏览器只读核对原 Kiwi 报价的往返行李和所有必付费用，仅分享公开页面及行程。",
              )}
            </p>
            <button
              type="button"
              className="secondary"
              disabled={busy}
              onClick={() => void act("verify_original")}
            >
              {t(
                "Let Alice verify the original Kiwi offer",
                "让 Alice 核实原来的 Kiwi 报价",
              )}
            </button>
          </>
        )}
      {view.state === "seller_only" && !view.connected && !production && !isNuitee && (
        <button
          type="button"
          className="primary"
          disabled={busy}
          onClick={connect}
        >
          {t("Connect LetsFG for checkout", "连接 LetsFG 购票")}
        </button>
      )}
      {authUrl && (
        <a href={authUrl} target="_blank" rel="noopener noreferrer">
          {t("Continue secure connection", "继续安全连接")}
        </a>
      )}
      {view.market && view.routes?.filter(r => !["queued", "searching", "offers"].includes(r.state)).map(r =>
        <small key={r.origin + r.destination}>{r.origin} → {r.destination} · {
          r.state === "no_verified_offer" ? t("No matching fare", "暂无符合条件的报价") :
          r.reason === "FLIGHT_NUITEE_TEST_PARTY" ? t("Choose one or two test adults", "可选择一位或两位测试成人") :
          r.reason === "FLIGHT_NUITEE_PRODUCTION_ACCESS_REQUIRED" ? t("No access to live fares", "暂时无权查询实时票价") :
          r.reason === "LETSFG_CONNECT_REQUIRED" ? t("Reconnect LetsFG", "需要重新连接 LetsFG") :
          t("Fare unavailable", "未能核实票价")}</small>)}
      {view.state === "market_empty" && (
        <button type="button" className="secondary" disabled={busy} onClick={
          view.routes?.some(r => r.reason === "LETSFG_CONNECT_REQUIRED") ? connect : () => void act("search")
        }>{view.routes?.some(r => r.reason === "LETSFG_CONNECT_REQUIRED") ? t("Reconnect LetsFG", "重新连接 LetsFG") : t("Search again", "重新查价")}</button>
      )}
      {view.state === "offers" && view.routes?.some(route => route.reason === "supplier_timeout") && (
        <button className="secondary" type="button" disabled={busy} onClick={() => void act("search")}>
          {t("Refresh unfinished fares", "重新查询未完成的票价")}
        </button>
      )}
      {(view.state === "offers" || (view.market && view.state === "searching")) && <>
        {choices.slice(0, visibleChoices).map(optionButton)}
        {choices.length > visibleChoices && <details className="other-flight-fares">
          <summary>{t(`More flights (${choices.length - visibleChoices})`, `其他航班（${choices.length - visibleChoices}）`)}</summary>
          {choices.slice(visibleChoices).map(optionButton)}
        </details>}
      </>}
      {view.id && agency && view.market && onPriceWatch && ["offers","review","seller_only","market_empty"].includes(view.state) && <button
        type="button" className="text-button" disabled={busy} onClick={()=>view.id&&onPriceWatch(view.id)}>{t("Watch the whole-trip fare","航班到价提醒")}</button>}
      {view.market && (view.fare_comparison || (view.state === "offers" && choices.length > 1)) &&
        <FareComparison value={view.fare_comparison} t={t} busy={busy} compare={compare}/>}
      {displayFare && (["review", "quote_verified", "seller_only", "card_pending", "reconfirm_original"].includes(view.state) || view.revised_terms || (isNuitee && receipt?.pnr)) && (
        <div>
          <p>
            <b>{isNuitee || production ? "Nuitée Connect" : "LetsFG"}</b> · {quoteLabel(displayFare, t)}
          </p>
          {[...displayFare.outbound, ...displayFare.inbound].map((seg, i) => (
            <p key={i}>
              {seg.flight} · {seg.origin} {seg.departs?.replace("T", " ")} →{" "}
              {seg.destination} {seg.arrives?.replace("T", " ")}
            </p>
          ))}
          {displayFare.checked_bags != null && displayFare.checked_bag_kg != null && (
            <p>
              {t("Checked baggage included", "已核实包含的托运行李")} ·{" "}
              {displayFare.checked_bags} × {displayFare.checked_bag_kg} kg
            </p>
          )}
        </div>
      )}
      {displayFare?.fare_conditions?.refundable && (
        <p>
          {t("Refund terms", "退票条款")} ·{" "}
          {fareRule(displayFare.fare_conditions.refundable, t)}
        </p>
      )}
      {displayFare?.fare_conditions?.changeable && (
        <p>
          {t("Change terms", "改签条款")} ·{" "}
          {fareRule(displayFare.fare_conditions.changeable, t)}
        </p>
      )}
      {view.state === "quote_verified" && <p role="status">{t(
        "Fare verified. Live payment isn't available. Nothing was booked.",
        "报价已核实。目前不能支付真实票款，还没有订票。",
      )}</p>}
      {view.state === "seller_only" && view.provider === "letsfg" && view.reason === "checked_baggage_unverified" && !!view.market?.checked_bag_kg && (
        <p role="status">{t(
          `LetsFG has yet to verify the total with ${view.market.checked_bag_kg} kg of checked baggage per person.`,
          `LetsFG 尚未核实包含每人 ${view.market.checked_bag_kg} 公斤托运行李的总价。`,
        )}</p>
      )}
      {isNuitee && ["review", "card_pending", "reconfirm_original"].includes(view.state) && selected?.payable && selected.total_minor != null && (
        <>
          {view.reason === "terms_changed" && <p role="status">{t("Review the changed fare before confirming.", "票价或条款有变，请核对后重新确认。")}</p>}
          {view.reason === "test_merchant_changed" && <p role="status">{t(
            "The test merchant changed. No order was submitted. Review the test payment again.",
            "测试商户已经更换，尚未提交订单。请重新核对测试付款。")}</p>}
          {view.state === "reconfirm_original" && <p role="status">{t("The original terms are available again. Reconfirm to book with the original test payment.", "原票价和行李条件已恢复。再次确认后将使用原测试付款出票。")}</p>}
          {agency ? <>
            <p>{t("Test travellers", "测试旅客")} {(view.test_travellers ?? ["John Doe"]).join(t(", ", "、"))} · {t("Visa ending 4242", "Visa 尾号 4242")}</p>
            <p>{t("The test merchant captures your Stripe test payment after Nuitée Air issues the ticket.", "Nuitée Air 签发测试客票后，测试商户通过 Stripe 核实扣款。")}</p>
            <p>{t("Alice will finish this order if you close the page.", "确认后可以关闭页面，Alice 会继续办理这笔订单。")}</p>
            {unverifiedPurchase ? <button type="button" className="secondary" disabled={busy}
              onClick={() => void run(reload)}>{t("Check original booking", "查回原订单")}</button> :
            <button type="button" className="primary" disabled={busy} onClick={() => void run(async () => {
              setUnverifiedPurchase(true);
              const next = await request<LiveCheckout>(`${root}/${view.id}/agency-test-purchase`, {
                method: "POST", headers: { Prefer: "respond-async" }, body: JSON.stringify({ conversation_id: chat, version: view.version,
                  amount_minor: selected.total_minor, currency: selected.currency, confirm_purchase: true }),
              });
              if (alive.current) {
                onUpdate(chat, next);
                setUnverifiedPurchase(false);
              }
            })}>{busy ? t("Rechecking your fare…", "正在核对最终票价…") : t("Confirm test purchase", "确认测试付款并出票")} · {currency(selected.total_minor, selected.currency)}</button>}
          </> : <>
            <p>{t("Nuitée sandbox can issue a test ticket with a card authorization only. No payment is captured.",
              "Nuitée 托管测试仅预授权，可签发测试客票，不会完成扣款。")}</p>
            <NuiteeSandboxCard view={view} chat={chat} amount={selected.total_minor} currency={selected.currency} t={t} onUpdate={onUpdate} onRecover={reload} disabled={busy} />
          </>}
        </>
      )}
      {!isNuitee && view.state === "review" &&
        selected?.payable &&
        selected.total_minor != null &&
        src && (
          <>
            {view.reason === "terms_changed" && (
              <p role="status">
                {t(
                  "The seller changed the terms. Review the revised fare before paying.",
                  "卖方已更改条款，请核对新总价后再确认。",
                )}
              </p>
            )}
            {window.isSecureContext ? (
              <details>
                <summary>
                  {t(
                    "Passenger details and payment confirmation",
                    "乘客资料与付款确认",
                  )}
                </summary>
                <LiveFlightPassengerForm
                  adults={src.request.adults}
                  passport={passport}
                  busy={busy}
                  t={t}
                  total={currency(selected.total_minor, selected.currency)}
                  onConfirm={async (passengers, email) => {
                    let submitted = false;
                    await run(async () => {
                      const next = await request<LiveCheckout>(
                        `${root}/${view.id}/confirm`,
                        {
                          method: "POST",
                          body: JSON.stringify({
                            conversation_id: chat,
                            version: view.version,
                            amount_minor: selected.total_minor,
                            currency: selected.currency,
                            confirm_purchase: true,
                            passengers,
                            contact_email: email,
                          }),
                        },
                      );
                      submitted = next.state !== "review";
                      if (alive.current) onUpdate(chat, next);
                    });
                    return submitted;
                  }}
                />
              </details>
            ) : (
              <p>
                {t(
                  "Open this review on the secure desk or HTTPS to enter passenger details.",
                  "请在本机桌面或 HTTPS 页面中填写乘客资料。",
                )}
              </p>
            )}
          </>
        )}
      {view.state === "seller_only" && (
        <div>
          <p>
            {t(
              "The seller has not verified the required checked baggage and all-in total.",
              "卖方还没有核实所需托运行李和含费总价。",
            )}
          </p>
          {canInspect && !production && (
            <>
              <p>
                {t(
                  `Alice can read the exact ${verificationSeller} listing in the cloud, for both directions. Only the public page and itinerary are shared.`,
                  `Alice 可以在云端只读核对这张 ${verificationSeller} 报价的往返条款，仅分享公开页面及行程。`,
                )}
              </p>
              <button
                type="button"
                className="primary"
                disabled={busy}
                onClick={() =>
                  void act(
                    verificationSeller === "Kiwi.com"
                      ? "verify_original"
                      : "verify_seller",
                    selected?.number,
                  )
                }
              >
                {verificationSeller === "Kiwi.com"
                  ? t(
                      "Let Alice verify the original Kiwi offer",
                      "让 Alice 核实原来的 Kiwi 报价",
                    )
                  : t(
                      "Let Alice verify this seller offer",
                      "让 Alice 核实这张卖方报价",
                    )}
              </button>
            </>
          )}
          {!canInspect && (
            <p>
              {t(
                "The current evidence does not establish an all-in fare for the requested baggage.",
                "当前报价仍未核实所需行李的含费总价。",
              )}
            </p>
          )}
          {(view.choices?.length ?? 0) > 1 && (
            <button
              type="button"
              className="secondary"
              disabled={busy}
              onClick={() => void act("other_offers")}
            >
              {view.market ? t("See other flights", "查看其他航班") : t("Check other matching offers", "核对其他符合原条件的报价")}
            </button>
          )}
        </div>
      )}
      {view.state === "seller_verification" && (
        <p role="status">
          {t(
            `Alice is checking the selected ${view.seller_check?.seller ?? "seller"} listing. The original fare will be repriced after this read.`,
            `Alice 正在核对选中的 ${view.seller_check?.seller ?? "卖方"} 报价，完成后会重新核实原选项。`,
          )}
        </p>
      )}
      {view.seller_check?.status === "unverified" && (
        <p>
          {t(
            "The exact listing did not establish all sectors, baggage and fees.",
            "这张卖方页面未能同时核实所有航段、行李和费用。",
          )}
        </p>
      )}
      {view.seller_check?.status === "page_verified" && (
        <p>
          {t("Verified on the selected listing", "已在所选页面核实")} ·{" "}
          {currency(
            view.seller_check.page_total_minor!,
            src?.currency ?? "HKD",
          )}{" "}
          · {view.seller_check.page_weight_kg} kg
        </p>
      )}
      {view.state === "bank_approval" && (
        <p role="status">
          {t(
            "Complete the seller’s bank verification, then check this original booking.",
            "请完成卖方的银行验证，然后查回这笔原订单。",
          )}
        </p>
      )}
      {view.state === "card_required" && (
        <p role="status">
          {t(
            "This wallet needs a valid payment method. Update it with LetsFG, then recheck the fare for fresh approval.",
            "这个钱包需要有效付款方式。请在 LetsFG 更新后重新核价并确认。",
          )}
        </p>
      )}
      {view.state === "missing_details" && (
        <p role="status">
          {t(
            "The supplier requested more passenger details. Recheck the fare to complete the private booking form.",
            "卖方需要补充乘客资料。请重新核价后在安全表格中补充。",
          )}
        </p>
      )}
      {view.revised_terms && <p role="status">{t("Terms changed. Ticketing is paused.", "卖方已更改条件，出票已暂停。")}</p>}
      {view.reason === "FLIGHT_NUITEE_CARD_AMOUNT_CHANGED" && <p role="status">{t("The original payment amount changed. Ticketing is paused.", "原付款金额与确认价不符，出票已暂停。")}</p>}
      {view.payment_unavailable ? (
        <p role="status">{view.reason === "SHOP_TEST_ENROLMENT_EXPIRED"
          ? t("Test payment has expired. Nothing was booked or charged.", "测试付款授权已到期。没有订票，也没有扣款。")
          : t("Test payment is unavailable. Nothing was booked or charged.", "测试付款暂不可用。没有订票，也没有扣款。")}</p>
      ) : view.reason === "SHOP_TEST_ENROLMENT_EXPIRED" && <p role="status">{t("The test merchant’s Stripe access expired.", "测试商户的 Stripe 授权已到期。")}</p>}
      {!view.revised_terms && view.reason !== "FLIGHT_NUITEE_CARD_AMOUNT_CHANGED" && ["uncertain", "needs_attention"].includes(view.state) && (
        <p role="status">
          {t(
            "The original order needs verification. Check it before initiating another purchase.",
            "原订单仍待核实，请先查回结果。",
          )}
        </p>
      )}
      {view.state === "ticketed_payment_pending" && <p role="status" data-read-start>{view.authorization_only
        ? t("Test ticket issued. Nuitée’s flight sandbox finishes with a card authorization.", "测试票已出票。Nuitée 航班沙盒只做预授权，流程已完成。")
        : t("Test ticket issued. Card capture pending.", "测试票已出票，实扣待核实。")}</p>}
      {agency && view.state === "processing" && <p role="status" data-read-start>{receipt?.held_minor != null
        ? t("Test Visa authorized. Alice is checking ticket issuance with Nuitée.", "测试 Visa 已预授权，Alice 正在向 Nuitée 核对出票结果。")
        : t("Purchase approved. Alice is checking the test payment.", "已收到购票确认，Alice 正在核对测试付款。")}</p>}
      {view.state === "paid_pending_ticket" && <p role="status" data-read-start>{t("Test card charged. Ticket issuance pending.", "测试卡已扣款，等待票号。")}</p>}
      {receipt?.ticket_numbers?.map(number => <p key={number}>{t("Test e-ticket", "测试电子客票号")} <b>{number}</b></p>)}
      {receipt?.last_verified && <p role="status">{t("Showing the last verified receipt while the original order is being checked.", "正在重查原订单，以下金额来自上次核实。")}</p>}
      {receipt?.pnr && (
        <p>
          <b>
            {t("Booking reference", "订座编号")} {receipt.pnr}
          </b>
        </p>
      )}
      {receipt?.charged_minor != null && (
        <p>
          {agency && <><b>{t("Stripe test merchant", "Stripe 测试商户")}</b> · Visa 4242 · </>}
          {receipt.last_verified ? t("Last verified charge", "上次核实扣款") : t("Verified charge", "已核实扣款")}{" "}
          {currency(receipt.charged_minor, receipt.currency ?? "HKD")}
        </p>
      )}
      {receipt?.held_minor != null && (
        <p>
          {t("Authorized hold", "预授权")}{" "}
          {currency(receipt.held_minor, receipt.currency ?? "HKD")}
        </p>
      )}
      {receipt?.action_url && (
        <a href={receipt.action_url} target="_blank" rel="noopener noreferrer">
          {view.state === "bank_approval"
            ? t("Complete bank verification", "完成银行验证")
            : t("Open supplier action", "打开卖方操作")}
        </a>
      )}
      {["card_required", "missing_details", "seller_only"].includes(
        view.state,
      ) && (
        <button
          className="secondary"
          type="button"
          disabled={busy}
          onClick={() => void act("search")}
        >
          {t("Recheck available fare", "重新核对报价")}
        </button>
      )}
      {[
        "bank_approval",
        "card_pending",
        "ticketed_payment_pending",
        "paid_pending_ticket",
        "held",
        "processing",
        "submitting",
        "uncertain",
        "needs_attention",
      ].includes(view.state) && (
        <button
          type="button"
          className="secondary"
          disabled={busy}
          onClick={() => void act("status")}
        >
          {t("Check original booking", "查回原订单")}
        </button>
      )}
      {view.state === "seller_only" && selected?.booking_url ? (
        <details>
          <summary>{t("Original seller links", "原卖方链接")}</summary>
          <p>
            <a
              href={selected.booking_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              {t("Selected LetsFG listing", "所选 LetsFG 报价")}
            </a>
          </p>
          <p>{sourceLink}</p>
        </details>
      ) : (
        sourceLink && <p>{sourceLink}</p>
      )}
      {error && !view.payment_unavailable && <p role="alert">{error}</p>}
    </section>
  );
}
