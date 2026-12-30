import { useEffect, useRef, useState, type RefObject } from "react";
import { ApiError, request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor, hkd } from "./commercePresentation";
import { ShopifyTestGuide } from "./ShopifyTestCheckout";
import { ContinuedCheckout, PendingCheckout, type Continued, type ReviewOffer } from "./CheckoutHandoff";
import { cancellationStage, type Cancellation } from "./FlightCancellation";
import { getFlightCheckout, LiveFlightCheckout, type LiveCheckout } from "./LiveFlightCheckout";
import { TicketCalendar, type ItineraryCalendar } from "./TicketCalendar";
import { OwnerCheckout } from "./OwnerCheckout";
import { outcomes, type OwnerRecord } from "./buyerRecord";

export type PurchaseFilter = "all" | "shop" | "flights" | "hotels";
type PurchaseSource = "shop" | "shopify" | "air" | "flight_sandbox" | "hotel" | "woo_demo" | "mews_demo" | "market_test" | "owner_checkout";
export type PurchaseFocus = {source:PurchaseSource; id:string; task?:string;filter:PurchaseFilter;manage:boolean; continuation?:Continued};
interface Purchase {
  owner_checkout?:OwnerRecord;
  reported_minor?:number;
  reported_returned?:number;
  trial_captured?:number;
  trial_refunded?:number;
  shop_units?:number;
  seller_site?:string;
  id: string;
  source: PurchaseSource;
  test_quantity?: number;
  item_url?: string;
  market?: string;
  options?: {color?:string;size?:string};
  test_total?: number;
  test_fees?: number;
  provider: string;
  status: string;
  currency: string;
  approved_minor: number | null;
  charged_minor: number | null;
  payment_basis?: "captured" | "intent_and_booking";
  amount_received_minor?: number;
  held_minor: number | null;
  net_minor?: number | null;
  refund_minor?: number | null;
  at: string | null;
  can_verify: boolean;
  can_repeat?: boolean;
  products?: string[];
  product_count?: number;
  origin?: string;
  destination?: string;
  departure?: string;
  return_date?: string;
  adults?: number;
  tickets?: number;
  hotel_name?: string;
  checkin?: string;
  checkout?: string;
}
type Leg = {
  origin: string;
  destination: string;
  flight: string;
  departs: string;
  arrives: string;
};
interface Detail extends Purchase {
  itinerary_calendar?: ItineraryCalendar;
  test_checkout_url?: string;
  room?: string;
  confirmation?: string;
  merchant_order?: string | number;
  shipping_minor?: number;
  pending_refund_minor?: number;
  items?: { name: string; sku: string; quantity: number }[];
  pnr?: string;
  ticket_numbers?: string[];
  ticket_holders?: { name: string; ticket_number: string }[];
  outbound?: Leg[];
  inbound?: Leg[];
  baggage_kg?: number;
  bags?: number;
  verified_at: string | null;
  review_conversation?:string;
  airline_cancel_stage?: string;
  airline_cancel_final?: Cancellation["final"];
}
interface Page {
  reviews?: ReviewOffer[];
  purchases: Purchase[];
  next: string | null;
}
const statuses: Record<string, [string, string]> = {
  air_cancel_pending: ["Cancellation requested", "已申请退票"],
  air_refund_pending: ["Tickets cancelled · Refund pending", "客票已取消，原卡退款处理中"],
  air_cancelled: ["Tickets cancelled", "客票已取消"],
  air_cancel_attention: ["Cancellation needs checking", "退票进度待核实"],
  paid: ["Paid", "已扣款"],
  ticketed: ["Ticket issued and paid", "已出票并扣款"],
  booked: ["Booking confirmed", "预订已确认"],
  ticketed_held: ["Ticket issued · Card authorized", "已出票 · 卡款仍为预授权"],
  ticketed_authorization_only: ["Test ticket issued · Authorization only", "测试票已出票 · 仅预授权"],
  hotel_confirmed: ["Room confirmed · Checking payment", "已订房 · 付款待核实"],
  hotel_paid: ["Room and test payment confirmed", "测试订房与付款已确认"],
  payment_unconfirmed: ["Test payment not confirmed", "测试付款结果待核实"],
  shopify_test_paid: ["Test payment verified", "测试付款已核实"],
  woo_simulated: ["Simulated checkout verified", "模拟支付已核实"],
  zinc_ordered: ["Test order placed", "模拟订单已下单"],
  zinc_shipped: ["Test shipment in transit", "模拟订单已发货"],
  zinc_delivered: ["Test delivery verified", "模拟订单已送达"],
  zinc_failed: ["Test order not completed", "模拟订单未完成"],
  mews_confirmed: ["Demo stay confirmed · unpaid", "演示预订已确认 · 未付款"],
  test_unverified: ["Check original test record", "测试结果待核实"],
  shopify_test_pending: ["Test payment not verified", "测试付款尚未核实"],
  held: ["Card authorized", "银行卡预授权"],
  paid_pending_ticket: ["Paid · Awaiting ticket", "已扣款 · 等待出票"],
  refunded: ["Refunded", "已全额退款"],
  partially_refunded: ["Partly refunded", "已部分退款"],
  refund_pending: ["Refund pending", "退款处理中"],
  refund_review: ["Refund needs checking", "退款待核实"],
  refund_retry: ["Refund needs checking", "退款待核实"],
  failed: ["Payment failed", "付款失败"],
  last_verified: ["Last verified record", "上次核实的记录"],
  needs_attention: ["Needs checking", "待核实"],
  checking: ["Processing", "处理中"],
};
const providers: Record<string, [string, string]> = {
  woo_test: ["WooCommerce test shop", "WooCommerce 测试商店"],
  woo_demo: ["WooCommerce · Dummy Payments", "WooCommerce · 模拟支付"],
  market_test: ["Zinc Sandbox", "Zinc 沙盒"],
  mews_demo: ["Mews demo hotel", "Mews 演示酒店"],
  shopify_dev: ["Shopify dev store", "Shopify 开发店"],
  nuitee_agency: [
    "Nuitée Air · Test merchant",
    "Nuitée Air · 测试商户",
  ],
  nuitee_sandbox: ["Nuitée hosted sandbox", "Nuitée 托管沙盒"],
  nuitee_hotel: ["Nuitée hotel sandbox", "Nuitée 酒店沙盒"],
  letsfg_test: ["LetsFG sandbox", "LetsFG 沙盒"],
  letsfg: ["LetsFG", "LetsFG"],
};
function title(p: Purchase, t: Translate) {
  if (p.source === "owner_checkout") {
    const name = p.products?.[0] || "";
    const store = p.seller_site && !name.startsWith(p.seller_site + " · ") ? p.seller_site + " · " : "";
    const test = p.provider === "stripe_trial" ? t("Stripe test · ", "Stripe 试付 · ") : "";
    return test + store + name + " × " + p.shop_units;
  }
  if (p.source === "market_test") return (p.products?.[0] || "Zinc") + " ×\u00a0" + p.test_quantity;
  if (p.source === "woo_demo") return (p.products?.[0] || "WooCommerce") + " ×\u00a0" + p.test_quantity;
  if (p.source === "mews_demo") return t("Mews demo hotel", "Mews 演示酒店");
  if (p.source === "shopify") return t("Shopify test checkout", "Shopify 测试结账") + " × " + p.test_quantity;
  if (p.source === "hotel") return p.hotel_name || t("Hotel booking", "酒店预订");
  if (p.source !== "shop")
    return p.origin && p.destination
      ? `${p.origin} → ${p.destination}`
      : t("Flight booking", "航班订单");
  const products = p.products ?? [];
  if (!products.length) return t("Shopping order", "购物订单");
  return (
    products.join(" + ") +
    ((p.product_count ?? 0) > products.length ? " …" : "")
  );
}
function money(value: number | null | undefined, currency: string) {
  return value == null
    ? undefined
    : currency === "HKD"
      ? hkd(value)
      : formatCurrencyMinor(value, currency);
}
function status(p: Purchase, t: Translate) {
  if(p.source==="owner_checkout"&&p.reported_returned)return p.reported_returned===p.reported_minor?
    t("Full refund · recorded by you","本人记录全额退款"):t("Partial refund · recorded by you","本人记录部分退款");
  if(p.source==="owner_checkout")return t(...(outcomes[p.status]??outcomes.unsure));
  return t(...(statuses[p.status] ?? statuses.needs_attention));
}

function summary(p: Purchase, t: Translate) {
  const label = status(p, t);
  if (p.provider === "woo_test") return t("Test shop", "测试购物") + " · " + label;
  if (["nuitee_agency", "nuitee_sandbox", "letsfg_test"].includes(p.provider)
    && p.status !== "ticketed_authorization_only") {
    return t("Test flight", "测试机票") + " · " + label;
  }
  return label;
}

function orderDate(p: Purchase) {
  if (p.checkin || p.departure) return p.checkin ?? p.departure;
  if (!p.at) return undefined;
  const at = new Date(p.at);
  return Number.isFinite(at.valueOf()) ? at.toLocaleDateString("sv-SE") : undefined;
}
function Receipt({
  purchase: p,
  t,
  verify,
  busy,
  verificationFailed,
  startManaged,
  rememberManaged,
  onOpenCalendar,
}: {
  purchase: Detail;
  t: Translate;
  verify: () => void;
  busy: boolean;
  verificationFailed: boolean;
  startManaged:boolean;
  rememberManaged:(value:boolean)=>void;
  onOpenCalendar?: (ref: string, dateHint?: string) => void;
}) {
  const [manage,setManage]=useState(startManaged);
  const [order,setOrder]=useState<LiveCheckout|null>(null);
  const [unavailable,setUnavailable]=useState(false);
  useEffect(()=>{
    if (!manage || !p.review_conversation) return;
    let active=true;
    setUnavailable(false);
    void getFlightCheckout(p.review_conversation,p.id).then(result=>{
      if(active && result.id===p.id && result.settlement==="agency_sandbox")setOrder(result);
    }).catch(()=>{if(active)setUnavailable(true);});
    return ()=>{active=false;};
  },[manage,p.review_conversation,p.id]);
  if(manage && p.review_conversation){
    return <article className="purchase-detail">
      <button className="text-button" type="button" onClick={()=>{rememberManaged(false);setManage(false);setOrder(null);verify();}}>
        {t("Back to receipt","返回购买收据")}</button>
      {order?<LiveFlightCheckout view={order} chat={p.review_conversation} t={t} onOpenCalendar={onOpenCalendar}
        onUpdate={(chat,latest)=>{if(chat===p.review_conversation && latest.id===p.id)setOrder(latest);}}/>:
        <p role="status">{unavailable?t("The original booking could not be verified.","暂未核实原预订。"):t("Opening the original booking…","正在打开原预订…")}</p>}
    </article>;
  }
  const holders = new Map(
    p.ticket_holders?.map((h) => [h.ticket_number, h.name]),
  );
  const hotel = p.source === "hotel" || p.source === "mews_demo";
  const marketTest = p.source === "market_test";
  const received = hotel && p.payment_basis === "captured" && p.amount_received_minor != null;
  const paidLabel = hotel
    ? received ? t("Amount received", "测试实收金额") : t("Test payment total", "测试付款金额")
    : p.source === "shopify" || p.source === "woo_demo" || marketTest ? t("Test amount", "模拟扣款") : t("Captured", "实际扣款");
  const fields: [string, string | undefined][] = [
    [
      t("Merchant", "商户"),
      t(...(providers[p.provider] ?? [p.provider, p.provider])),
    ],
    [
      marketTest ? t("Zinc test reference", "Zinc 测试单号") : t("Order number", "商家订单号"),
      typeof p.merchant_order === "string" ? p.merchant_order
        : p.merchant_order ? "#" + p.merchant_order : undefined,
    ],
    [marketTest ? t("Test ceiling", "模拟订单上限") : p.source === "shopify" ? t("Test subtotal", "测试小计") : t("Approved total", "确认总额"), money(p.approved_minor, p.currency)],
    [t("Store region", "站点地区"), p.market],
    [t("Requested options", "要求规格"), [p.options?.color,p.options?.size].filter(Boolean).join(" ") || undefined],
    [t("Simulated total", "模拟订单金额"), money(p.test_total,p.currency)],
    [t("Simulated processing fees", "模拟处理费"), money(p.test_fees,p.currency)],
    [t("Check-in", "入住"), p.checkin],
    [t("Check-out", "退房"), p.checkout],
    [t("Room", "房型"), p.room],
    [t("Guests", "入住人数"), hotel && p.adults ? String(p.adults) : undefined],
    [t("Hotel confirmation", "酒店确认码"), p.confirmation ?? undefined],
    [marketTest ? t("Simulated authorization","测试卡预授权") : t("Card authorization", "预授权"), money(p.held_minor, p.currency)],
    [paidLabel, money(received ? p.amount_received_minor : p.charged_minor, p.currency)],
    [t("Delivery", "运费"), money(p.shipping_minor, p.currency)],
    [t("Settled refund", "已退金额"), money(p.refund_minor, p.currency)],
    [
      t("Pending refund", "待结算退款"),
      p.pending_refund_minor
        ? money(p.pending_refund_minor, p.currency)
        : undefined,
    ],
    [t("Net paid", "净扣款"), money(p.net_minor, p.currency)],
    [t("Booking reference", "订座编号"), p.pnr],
    [
      t("Checked baggage", "托运行李"),
      p.bags && p.baggage_kg ? `${p.bags} × ${p.baggage_kg} kg` : undefined,
    ],
  ];
  return (
    <article
      className="purchase-detail"
      aria-label={t("Purchase receipt", "购买收据")}
    >
      <h4>{title(p, t)}</h4>
      {marketTest && <>
        <p>{t("Zinc simulation only. No marketplace order, real payment or shipment.", "仅为 Zinc 测试记录。商城没有收到订单，不扣款、不发货。")}</p>
        {p.held_minor && !p.charged_minor ? <p>{t("Test authorization only. No capture confirmed.", "测试卡只有预授权，未核实扣款。")}</p> : null}
        {p.item_url && <a href={p.item_url} rel="noreferrer noopener" target="_blank">{t("Original product","原商品页")}</a>}
      </>}
      {p.status === "payment_unconfirmed" && (
        <p role="status">{t("Check the original payment on the device where you started it. Avoid placing another order.",
          "请先在发起付款的设备上核对原订单，暂时不要重新下单。")}</p>
      )}
      <p>
        {verificationFailed && t("Previous record · ", "上次记录 · ")}
        {p.airline_cancel_stage?cancellationStage(p.airline_cancel_stage,t):status(p, t)}
      </p>
      {p.items?.length && p.source !== "woo_demo" ? (
        <ul>
          {p.items.map((item) => (
            <li key={item.sku}>
              {item.name} × {item.quantity}
            </li>
          ))}
        </ul>
      ) : null}
      <dl>
        {fields.map(([label, value]) =>
          value === undefined ? null : (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ),
        )}
      </dl>
      {hotel && p.status === "hotel_paid" && !received && !verificationFailed && (
        <small>{t(
          "The payment and booking totals match. The processor did not report a separate amount received.",
          "付款金额与订房总额一致。支付方未单独返回实收金额。",
        )}</small>
      )}
      {!!p.ticket_numbers?.length && (
        <div className="purchase-ticket-numbers">
          <b>{p.airline_cancel_stage?t("Original e-ticket numbers", "原电子客票号"):t("E-ticket numbers", "电子客票号")}</b>
          {p.ticket_numbers.map((n) => (
            <span key={n}>
              {holders.get(n) ? holders.get(n) + " · " : ""}
              {n}
            </span>
          ))}
        </div>
      )}
      {(
        [
          ["Outbound", "去程", p.outbound],
          ["Return", "回程", p.inbound],
        ] as const
      ).map(([en, zh, legs]) =>
        legs?.length ? (
          <details key={en}>
            <summary>
              {t(en, zh)} · {legs[0].departs.slice(0, 10)}
            </summary>
            {legs.map((leg) => (
              <p key={leg.departs + leg.flight}>
                {leg.flight} · {leg.origin} → {leg.destination}
                <br />
                {leg.departs.slice(0, 16).replace("T", " ")} →{" "}
                {leg.arrives.slice(0, 16).replace("T", " ")}
              </p>
            ))}
          </details>
        ) : null,
      )}
      {p.itinerary_calendar?.state === "saved" && (
        <TicketCalendar value={p.itinerary_calendar} t={t} busy={busy} open={onOpenCalendar} />
      )}
      {p.can_verify && (
        <button
          className="secondary"
          type="button"
          disabled={busy}
          onClick={verify}
        >
          {t("Verify original purchase", "核验原单")}
        </button>
      )}
      {p.source === "shopify" && p.status === "shopify_test_pending" && (
        !busy && p.verified_at && p.test_checkout_url ? <>
          <p>{t("This test draft is still unpaid. Use only the Test payment gateway.",
            "原测试草稿尚未付款。请只使用 Shopify 测试支付网关。")}</p>
          <ShopifyTestGuide t={t} />
          <a className="secondary" href={p.test_checkout_url} target="_blank"
            rel="noopener noreferrer" referrerPolicy="no-referrer">
            {t("Continue test checkout", "继续测试付款")}
          </a>
        </> : !busy && <p>{t("Verify the original draft to resume test checkout.",
          "核验原单后，可以继续未完成的测试付款。")}</p>
      )}
      {p.review_conversation && !verificationFailed && <button type="button" className="secondary" disabled={busy} onClick={()=>{rememberManaged(true);setManage(true);}}>
        {t("Manage this test booking","管理这张测试机票")}</button>}
      <small>
        {verificationFailed ? t("The current status is unknown. Check the original before trying again.",
          "当前状态待确认，请先核对原单，避免重复提交。") : p.verified_at
          ? t("Verified with the original providers", "已从原商户核验")
          : t("Saved purchase record", "已保存的交易记录")}
      </small>
    </article>
  );
}

export function PurchaseHistory({
  t,
  task,
  initial,
  onRepeat,
  focus,
  onOpenCalendar,
}: {
  t: Translate;
  task?: string;
  initial: PurchaseFilter;
  onRepeat: (id:string) => void;
  focus:RefObject<PurchaseFocus|null>;
  onOpenCalendar?: (ref: string, dateHint?: string) => void;
}) {
  const [filter, setFilter] = useState(() => {
    const saved = focus.current;
    return saved && saved.task === task ? saved.filter : initial;
  });
  const [page, setPage] = useState<Page>({ purchases: [], next: null });
  const [selected, setSelected] = useState<Detail | null>(null);
  const [continued, setContinued] = useState<Continued | null>(null);
  const [busy, setBusy] = useState(true),
    [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const last = useRef<AbortController | null>(null);
  // The original invoice is a temporary handoff, never part of the list or
  // a saved selection. Recheck it after a tab switch or a failed verification.
  const clearInvoice = () => setSelected(old => old?.test_checkout_url
    ? { ...old, test_checkout_url: undefined, verified_at: null } : old);
  useEffect(() => {
    const hidden = () => { if (document.hidden) clearInvoice(); };
    document.addEventListener("visibilitychange", hidden);
    return () => document.removeEventListener("visibilitychange", hidden);
  }, []);
  function start() {
    last.current?.abort();
    const next = new AbortController();
    last.current = next;
    setBusy(true);
    setError("");
    return next;
  }
  const query = (params: Record<string, string>) =>
    new URLSearchParams({
      ...params,
      ...(task ? { task_id: task } : {}),
    }).toString();
  const load = async (cursor?: string) => {
    const ctl = start();
    try {
      const next = await request<Page>(
        "/assistant/purchases?" +
          query({ kind: filter, ...(cursor ? { cursor } : {}) }),
        { signal: ctl.signal },
      );
      if (!ctl.signal.aborted)
        setPage((old) =>
          cursor
            ? {
                reviews: old.reviews,
                next: next.next,
                purchases: [
                  ...old.purchases,
                  ...next.purchases.filter(
                    (p) =>
                      !old.purchases.some(
                        (o) => o.source === p.source && o.id === p.id,
                      ),
                  ),
                ],
              }
            : next,
        );
    } catch {
      if (!ctl.signal.aborted)
        setError(
          t("Purchase records could not be loaded.", "暂时无法读取购买记录。"),
        );
    } finally {
      if (!ctl.signal.aborted) setBusy(false);
    }
  };
  useEffect(() => {
    let active=true;
    setSelected(null);
    setPage({ purchases: [], next: null });
    const saved=focus.current;
    void load().then(()=>{
      if (active && saved && saved === focus.current && saved.task === task && saved.filter === filter) {
        // Only read the existing claim after a transport interruption.
        if (saved.continuation) setContinued(saved.continuation);
        else void open(saved,false,true);
      }
    });
    const invalidate = (event:Event) => {
      setContinued(null);
      if(event.type!=="desk:session" || (event as CustomEvent).detail?.reason!=="connected") focus.current=null;
      last.current?.abort();
      setSelected(null);
      setPage({ purchases: [], next: null });
      setReload((n) => n + 1);
    };
    const events = [
      "desk:session",
      "desk:auth-required",
      "desk:personal-context",
    ];
    events.forEach((event) => window.addEventListener(event, invalidate));
    return () => {
      active=false;
      last.current?.abort();
      events.forEach((event) => window.removeEventListener(event, invalidate));
    };
  }, [filter, task, reload]);
  async function open(p: Pick<Purchase,"source"|"id">, verify = false, restoring=false) {
    if(!verify&&!restoring)focus.current={source:p.source,id:p.id,task,filter,manage:false};
    const ctl = start();
    if (!verify) setSelected(null);
    else setSelected(old => old && { ...old, test_checkout_url: undefined, verified_at: null });
    try {
      const { test_checkout_url, ...detail } = await request<Detail>(
        "/assistant/purchases/" +
          p.source +
          "/" +
          encodeURIComponent(p.id) +
          "?" +
          query(verify ? { verify: "true" } : {}),
        { signal: ctl.signal },
      );
      if (!ctl.signal.aborted) {
        setSelected(verify && !document.hidden && test_checkout_url
          ? { ...detail, test_checkout_url } : detail);
        if (verify)
          setPage((old) => ({
            ...old,
            purchases: old.purchases.map((item) =>
              item.source === detail.source && item.id === detail.id
                ? detail
                : item,
            ),
          }));
      }
    } catch (cause) {
      if (ctl.signal.aborted) return;
      if (cause instanceof ApiError && [401, 403, 404].includes(cause.status)) {
        focus.current = null;
        setSelected(null);
        setPage({ purchases: [], next: null });
      }
      setError(
        verify
          ? t("The original provider could not verify this record yet.", "暂未取得原商户的最新回执。")
          : t("This purchase is no longer available.", "这条购买记录暂时不可用。"),
      );
    } finally {
      if (!ctl.signal.aborted) setBusy(false);
    }
  }
  async function resume(review:ReviewOffer) {
    if (busy) return;
    const ctl=start();
    focus.current=null;
    try {
      const next=await request<Continued>("/assistant/purchases/resume",{
        method:"POST",signal:ctl.signal,
        body:JSON.stringify({id:review.id,source:review.source,version:review.version,task_id:task})
      });
      if (!ctl.signal.aborted && next.id===review.id && next.source===review.source) {
        focus.current={source:next.source,id:next.id,task,filter,manage:false,continuation:next};
        setContinued(next);
      }
    } catch (cause) {
      if (ctl.signal.aborted) return;
      // The claim may have committed elsewhere. A retry reloads the list,
      // never the old claim or payment request.
      setPage(old => ({
        ...old,
        reviews: old.reviews?.filter(item => item.id !== review.id || item.source !== review.source),
      }));
      setError(cause instanceof ApiError && cause.status === 409
        ? t("This review moved or changed. Refresh purchases to see the current offer.",
            "这份报价已变化或已在其他设备接续，请刷新订单。")
        : t("I couldn’t verify the handoff. Refresh purchases before continuing.",
            "暂未确认接续结果，请刷新订单查看。"));
    } finally {
      if (!ctl.signal.aborted) setBusy(false);
    }
  }
  return (
    <section
      className="purchase-history"
      aria-label={t("Purchase history", "购买记录")}
    >
      <h3>{t("Purchase history", "购买记录")}</h3>
      {continued ? <ContinuedCheckout item={continued} t={t} onOpenCalendar={onOpenCalendar} onReturn={()=>{
        focus.current=null;
        setContinued(null);
        setReload(n=>n+1);
      }}/> : selected ? (
        <>
          <button
            type="button"
            className="text-button"
            onClick={() => {
              focus.current=null;
              last.current?.abort();
              setBusy(false);
              setError("");
              setSelected(null);
            }}
          >
            {t("Back to purchases", "返回订单列表")}
          </button>
          {selected.owner_checkout?<OwnerCheckout t={t} record={selected.owner_checkout}
            update={record=>{
              const fields={status:record.status,reported_minor:record.report?.amount_minor,reported_returned:record.report?.returned_minor,
                trial_captured:record.trial?.captured,trial_refunded:record.trial?.refunded,
                currency:record.report?.currency??record.currency,shop_units:record.report?.units??record.selected.units};
              setSelected(old=>old?.id===record.id?{...old,...fields,owner_checkout:record}:old);
              setPage(old=>({...old,purchases:old.purchases.map(p=>p.id===record.id?{...p,...fields}:p)}));
            }}
            reload={()=>void open(selected)}/>:<Receipt
            key={selected.source + "/" + selected.id}
            purchase={selected}
            onOpenCalendar={onOpenCalendar}
            t={t}
            startManaged={focus.current?.id===selected.id && focus.current.manage}
            rememberManaged={value=>{if(focus.current?.id===selected.id)focus.current.manage=value;}}
            verify={() => void open(selected, true)}
            busy={busy}
            verificationFailed={Boolean(error)}
          />}
          {selected.can_repeat && !error && <button className="secondary" type="button" disabled={busy}
            onClick={()=>onRepeat(selected.id)}>
            {t("Price this basket again", "按原清单重新核价")}
          </button>}
        </>
      ) : (
        <>
          <div
            className="purchase-filters"
            role="group"
            aria-label={t("Purchase type", "订单类型")}
          >
            {(
              [
                ["all", "All", "全部"],
                ["shop", "Shopping", "购物"],
                ["flights", "Flights", "机票"],
                ["hotels", "Hotels", "酒店"],
              ] as const
            ).map(([value, en, zh]) => (
              <button
                type="button"
                aria-pressed={filter === value}
                key={value}
                onClick={() => setFilter(value)}
              >
                {t(en, zh)}
              </button>
            ))}
          </div>
          {!!page.reviews?.length && <PendingCheckout reviews={page.reviews} onResume={review=>void resume(review)} t={t} busy={busy}/>}
          <ul className="purchase-list">
            {page.purchases.map((item) => {
              const date = orderDate(item);
              const paid = item.provider==="stripe_trial" ? (item.trial_captured==null?item.test_total:item.trial_captured-(item.trial_refunded??0)):
                item.source === "owner_checkout" ? (item.reported_minor==null?null:item.reported_minor-(item.reported_returned??0)) :
                item.source === "market_test" ? item.test_total :
                item.net_minor ??
                item.charged_minor ??
                item.held_minor ??
                item.approved_minor;
              return (
                <li key={item.source + item.id}>
                  <button type="button" onClick={() => void open(item)}>
                    <strong>{title(item, t)}</strong>
                    <span>
                      {summary(item, t)}
                      {date && <> · <time dateTime={date} style={{ whiteSpace: "nowrap" }}>{date}</time></>}
                    </span>
                    <b>{money(paid, item.currency)}</b>
                  </button>
                </li>
              );
            })}
          </ul>
          {page.next && (
            <button
              type="button"
              className="text-button"
              disabled={busy}
              onClick={() => void load(page.next!)}
            >
              {t("Earlier purchases", "更早的订单")}
            </button>
          )}
          {!busy && !error && !page.purchases.length && !page.reviews?.length && (
            <p>
              {t(
                "No submitted purchases in this view.",
                "这里还没有已提交的订单。",
              )}
            </p>
          )}
        </>
      )}
      {busy && <p role="status">{t("Checking…", "正在核对…")}</p>}
      {error && (
        <p role="alert">
          {error}{" "}
          <button
            className="text-button"
            type="button"
            onClick={() =>
              selected ? void open(selected, true) : setReload((n) => n + 1)
            }
          >
            {selected ? t("Retry", "重试") : t("Refresh purchases", "刷新订单")}
          </button>
        </p>
      )}
    </section>
  );
}
