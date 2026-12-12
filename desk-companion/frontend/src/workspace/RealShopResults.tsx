import { useEffect, useRef, useState } from "react";
import { request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import { ShopGuestCheckout } from "./ShopGuestCheckout";

export type RealShopQuery = {
  query: string;
  country: string;
  currency: string;
  max_unit_minor?: number;
  max_total_minor?: number;
  quantity?: number;
  color?: string;
  size?: string;
};
export type CatalogHandle = {
  token: string;
  query: RealShopQuery;
  observed_at: string;
  expires: string;
};
type Offer = {
  number: number;
  title: string;
  variant: string;
  seller: string;
  product_url: string;
  image?: string;
  amount_minor: number;
  currency: string;
  available: boolean | null;
  within_budget?: boolean;
  options?: Partial<Record<"color" | "size" | "capacity", string>>;
  rating?: { value: number; count: number };
};
type Catalog = CatalogHandle & {
  offers: Offer[];
  guest_draft?: { number: number; quantity: number };
  checked_offer?: CheckedOffer;
  comparison?: {
    priced: number;
    rated: number;
    lowest_price?: number[];
    most_reviewed?: number[];
    tradeoff?: {
      cheapest: number; alternative: number; difference_minor: number;
      currency: string; quantity: number; cheapest_count: number; alternative_count: number;
    };
  };
};
type CheckedOffer = Offer & {
  comparison?: Catalog["comparison"];
  checkout_url?: string;
  checked_at: string;
  expires: string;
  price_changed: boolean;
  within_unit_budget: boolean;
  guest_checkout_available: boolean;
  existing_quantity: number | null;
};

const markets = [
  ["HK", "HKD", "香港"],
  ["US", "USD", "美国"],
  ["GB", "GBP", "英国"],
  ["JP", "JPY", "日本"],
  ["SG", "SGD", "新加坡"],
] as const;
function amount(value: number, currency: string) {
  return formatCurrencyMinor(value, currency);
}

export function RealShopResults({
  handle,
  chat,
  t,
  onSearch,
}: {
  handle: CatalogHandle;
  chat: string;
  t: Translate;
  onSearch: (query: RealShopQuery) => void;
}) {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [detail, setDetail] = useState<CheckedOffer | null>(null);
  const [expired, setExpired] = useState(false);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState<number | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [expanded, setExpanded] = useState(false);
  const quantity = handle.query.quantity ?? 1;
  const tradeoff = catalog?.comparison?.tradeoff;
  const [market, setMarket] = useState(handle.query.country);
  const [keywords, setKeywords] = useState(handle.query.query);
  const priceDigits = (cc: string) =>
    new Intl.NumberFormat("en", {
      style: "currency",
      currency: cc,
    }).resolvedOptions().maximumFractionDigits ?? 2;
  const [limit, setLimit] = useState(
    handle.query.max_unit_minor == null
      ? ""
      : String(
          handle.query.max_unit_minor /
            10 ** priceDigits(handle.query.currency),
        ),
  );
  const chosenCurrency =
    markets.find((m) => m[0] === market)?.[1] ?? handle.query.currency;
  const [totalLimit, setTotalLimit] = useState(handle.query.max_total_minor == null
    ? "" : String(handle.query.max_total_minor / 10 ** priceDigits(handle.query.currency)));
  const pending = useRef<AbortController | null>(null);
  const expires = Math.min(
    Date.parse(handle.expires),
    Date.parse(handle.observed_at) + 9 * 60000,
  );
  const root = "/assistant/shopify-catalog/" + encodeURIComponent(handle.token);
  const query = "?conversation_id=" + encodeURIComponent(chat);
  const returning = catalog?.offers.find(
    (offer) => offer.number === catalog.guest_draft?.number,
  );
  useEffect(() => {
    let active = true;
    const reset = () => {
      pending.current?.abort();
      setCatalog(null);
      setDetail(null);
      setBusy(null);
    };
    const hide = () => {
      reset();
      setExpired(true);
    };
    const load = () => {
      reset();
      setError(false);
      if (!Number.isFinite(expires) || expires <= Date.now()) {
        hide();
        return;
      }
      if (document.hidden) return;
      setExpired(false);
      const controller = new AbortController();
      pending.current = controller;
      request<Catalog>(root + query, { signal: controller.signal })
        .then((value) => {
          if (active && !controller.signal.aborted && Date.now() < expires) {
            setCatalog(value);
            if (value.checked_offer) {
              const draft = value.guest_draft;
              setDetail({
                ...value.checked_offer,
                existing_quantity: draft?.number === value.checked_offer.number ?
                  draft.quantity : value.checked_offer.existing_quantity,
              });
            }
          }
        })
        .catch((reason) => {
          if (!active || controller.signal.aborted) return;
          if (reason?.status === 410) hide();
          else setError(true);
        });
    };
    load();
    const timer = setTimeout(
      hide,
      Math.max(0, Math.min(9 * 60000, expires - Date.now())),
    );
    const visibility = () => {
      if (document.hidden) reset();
      else load();
    };
    document.addEventListener("visibilitychange", visibility);
    for (const event of [
      "desk:session",
      "desk:auth-required",
      "desk:personal-context",
    ])
      window.addEventListener(event, hide);
    return () => {
      active = false;
      pending.current?.abort();
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", visibility);
      for (const event of [
        "desk:session",
        "desk:auth-required",
        "desk:personal-context",
      ])
        window.removeEventListener(event, hide);
    };
  }, [root, query, expires, attempt]);
  async function inspect(number: number) {
    if (expired || Date.now() >= expires) {
      setCatalog(null);
      setDetail(null);
      setExpired(true);
      return;
    }
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setBusy(number);
    setError(false);
    setDetail(null);
    try {
      const value = await request<CheckedOffer>(
        root + "/choices/" + number + query,
        { signal: controller.signal },
      );
      if (!controller.signal.aborted && Date.now() < expires) {
        setDetail(value);
        setCatalog(previous => previous && ({
          ...previous, comparison: value.comparison,
          offers: previous.offers.map(offer => offer.number === value.number ? value : offer),
        }));
      }
    } catch (reason) {
      if (controller.signal.aborted) return;
      if ((reason as { status?: number })?.status === 410) {
        setExpired(true);
        setCatalog(null);
      } else setError(true);
    } finally {
      if (!controller.signal.aborted) setBusy(null);
    }
  }
  function refine(event: React.FormEvent) {
    event.preventDefault();
    const currency = chosenCurrency;
    const digits = priceDigits(currency);
    const ceiling = limit.trim()
      ? Math.round(Number(limit) * 10 ** digits)
      : null;
    const totalCeiling = totalLimit.trim()
      ? Math.round(Number(totalLimit) * 10 ** digits)
      : null;
    if (keywords.trim())
      onSearch({
        query: keywords.trim(),
        country: market,
        currency,
        ...(handle.query.quantity == null ? {} : { quantity: handle.query.quantity }),
        ...(keywords.trim() === handle.query.query && handle.query.color ? { color: handle.query.color } : {}),
        ...(keywords.trim() === handle.query.query && handle.query.size ? { size: handle.query.size } : {}),
        ...(ceiling == null ? {} : { max_unit_minor: ceiling }),
        ...(totalCeiling == null ? {} : { max_total_minor: totalCeiling }),
      });
  }
  return (
    <section
      className="commerce-order real-shop-results"
      data-quote-list={!!catalog?.offers.length && !detail && !returning && !error && busy === null}
      aria-label={t("Shopify merchant offers", "Shopify 真实商品报价")}
    >
      <header>
        <strong>{t("Real shop prices", "真实商品报价")}</strong>
        <span>
          Shopify · {handle.query.country} · {handle.query.currency}
        </span>
      </header>
      <p>
        {handle.query.query}
        {handle.query.color && ` · ${handle.query.color}`}
        {handle.query.size && ` · ${handle.query.size}`}
        {handle.query.quantity && ` · × ${handle.query.quantity}`}
        {handle.query.max_unit_minor != null && (
          <>
            {" "}
            · {t("Unit budget", "单件预算")}{" "}
            {amount(handle.query.max_unit_minor, handle.query.currency)}
          </>
        )}
        {handle.query.max_total_minor != null && <>
          {" · "}{t("Order budget", "整单预算")}{" "}
          {amount(handle.query.max_total_minor, handle.query.currency)}
        </>}
      </p>
      {expired ? (
        <p role="status">
          {t("These prices have expired.", "本次报价已过期。")}{" "}
          <button
            type="button"
            className="text-button"
            onClick={() => onSearch(handle.query)}
          >
            {t("Check current prices", "查询当前售价")}
          </button>
        </p>
      ) : (
        <>
          {!catalog && !error && (
            <p role="status">
              {t("Reading merchant offers…", "正在读取商家报价…")}
            </p>
          )}
          {catalog && (
            <>
              {tradeoff && !detail && <p className="catalogue-price-note">
                {t(
                  `For ${tradeoff.quantity}, option ${tradeoff.cheapest} saves ${amount(tradeoff.difference_minor,tradeoff.currency)} before delivery and tax. It has ${tradeoff.cheapest_count} rating(s) compared with ${tradeoff.alternative_count} for option ${tradeoff.alternative}.`,
                  `按 ${tradeoff.quantity} 件算，第 ${tradeoff.cheapest} 款比第 ${tradeoff.alternative} 款省 ${amount(tradeoff.difference_minor,tradeoff.currency)}，运费和税费另计。两款分别有 ${tradeoff.cheapest_count} 条和 ${tradeoff.alternative_count} 条评分。`,
                )}
              </p>}
              <ul className="real-product-list">
                {catalog.offers.slice(0, expanded ? undefined : 3).map((offer) => (
                  <li key={offer.number}>
                    <button
                      type="button"
                      className="real-product-choice"
                      aria-pressed={detail?.number === offer.number}
                      disabled={busy !== null}
                      onClick={() => void inspect(offer.number)}
                    >
                      {offer.image && (
                        <img
                          alt=""
                          src={offer.image}
                          loading="lazy"
                          referrerPolicy="no-referrer"
                          onError={(e) => {
                            e.currentTarget.hidden = true;
                          }}
                        />
                      )}
                      <span>
                        <b>{offer.number}. {offer.title}</b>
                        <small>{offer.seller}</small>
                        {offer.available !== true && <small>{offer.available === false
                          ? t("Out of stock", "已缺货") : t("Stock not verified", "库存待核对")}</small>}
                        {offer.within_budget === false && <small>{t("Over budget", "超出预算")}</small>}
                        {(offer.options?.color || offer.options?.size || offer.options?.capacity) && (
                          <small>{[offer.options.color, offer.options.size, offer.options.capacity].filter(Boolean).join(" · ")}</small>
                        )}
                        {offer.rating && (
                          <small>{offer.rating.value}/5 · {t(offer.rating.count === 1 ? "1 rating" : `${offer.rating.count} ratings`, `${offer.rating.count} 条评分`)}</small>
                        )}
                        {catalog.comparison && catalog.comparison.rated > 1 &&
                          catalog.comparison.most_reviewed?.length === 1 && catalog.comparison.most_reviewed[0] === offer.number &&
                          <small className="comparison-note">{t("Most ratings", "评价数最多")}</small>}
                      </span>
                      <strong>
                        {amount(offer.amount_minor, offer.currency)}
                        {quantity > 1 && <small>{t("Subtotal", "小计")} {amount(offer.amount_minor * quantity, offer.currency)}</small>}
                        {catalog.comparison && catalog.comparison.priced > 1 &&
                          catalog.comparison.lowest_price?.length === 1 && catalog.comparison.lowest_price[0] === offer.number &&
                          <small className="comparison-note">{t(`Lowest in ${offer.currency}`, `${offer.currency} 商品价最低`)}</small>}
                      </strong>
                    </button>
                  </li>
                ))}
              </ul>
              {catalog.offers.length > 3 && (
                <button className="text-button" type="button" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
                  {expanded ? t("Show fewer", "收起") : t(`Show all ${catalog.offers.length} offers`, `查看全部 ${catalog.offers.length} 款`)}
                </button>
              )}
              {!catalog.offers.length && (
                <p>
                  {t(
                    "This search did not verify an available match.",
                    "本次查询未核实到符合条件的在售款式。",
                  )}
                </p>
              )}
              {!!catalog.offers.length && (
                <p className="catalogue-price-note">
                  {t(
                    "Select an item to verify its variant and seller. Unit prices exclude any unverified shipping or taxes.",
                    "选一款核对商家和款式。这里列的是单件商品价，运费及适用税费以商家结账为准。",
                  )}
                </p>
              )}
            </>
          )}
          {busy !== null && (
            <p role="status">
              {t(
                "Rechecking the selected variant…",
                "正在向商家目录复核所选款式…",
              )}
            </p>
          )}
          {detail && (
            <section
              className="real-product-detail"
              aria-label={t("Verified merchant variant", "已核验的商家款式")}
            >
              <strong>{detail.number}. {detail.title}</strong>
              <p>
                {detail.seller} · {detail.variant}
              </p>
              <p>
                {t("Current unit price", "当前单件价")}{" "}
                <b>{amount(detail.amount_minor, detail.currency)}</b> ·{" "}
                {detail.available === true
                  ? t("Listed in stock", "商店显示有货")
                  : detail.available === false
                    ? t("Unavailable", "暂不可售")
                    : t("Stock unverified", "库存待核实")}
              </p>
              {detail.price_changed && (
                <p role="status">
                  {t("The price changed after the search.", "商家价格已更新。")}
                </p>
              )}
              {quantity > 1 && <p>{t("Item subtotal", "商品小计")} · {quantity} × {amount(detail.amount_minor, detail.currency)} = <b>{amount(detail.amount_minor * quantity, detail.currency)}</b></p>}
              {!detail.within_unit_budget && (
                <p role="status">
                  {t("Above your unit budget", "已超出单件预算")}
                </p>
              )}
              {detail.within_unit_budget && detail.within_budget === false && <p role="status">
                {t("The item subtotal exceeds your order budget.", "商品小计已超过整单预算。")}
              </p>}
              <div className="classroom-search-actions">
                <a
                  href={detail.product_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {t("Merchant product page", "商家商品页")}
                </a>
                {detail.checkout_url && (
                  <a
                    className="secondary"
                    href={detail.checkout_url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {t("Review checkout with seller", "到商家核对结账")}
                  </a>
                )}
              </div>
              {(detail.guest_checkout_available ||
                detail.existing_quantity) && (
                <ShopGuestCheckout
                  key={detail.number + "/" + detail.checked_at}
                  path={root + "/choices/" + detail.number + "/checkout"}
                  query={query}
                  unit={detail.amount_minor}
                  currency={detail.currency}
                  expires={expires}
                  existingQuantity={detail.existing_quantity}
                  requestedQuantity={handle.query.quantity}
                  budget={handle.query.max_total_minor}
                  budgetCurrency={handle.query.currency}
                  t={t}
                  recheck={() => void inspect(detail.number)}
                />
              )}
            </section>
          )}
          {!detail && busy === null && returning && catalog?.guest_draft && (
            <ShopGuestCheckout
              key={"resume-" + returning.number}
              path={root + "/choices/" + returning.number + "/checkout"}
              query={query}
              unit={returning.amount_minor}
              currency={returning.currency}
              expires={expires}
              existingQuantity={catalog.guest_draft.quantity}
              budget={handle.query.max_total_minor}
              budgetCurrency={handle.query.currency}
              t={t}
              recheck={() => void inspect(returning.number)}
            />
          )}
          {error && (
            <p role="alert">
              {t(
                "The selected offer could not be verified.",
                "暂未核实所选报价。",
              )}{" "}
              <button
                type="button"
                className="text-button"
                onClick={() => setAttempt((n) => n + 1)}
              >
                {t("Reload current options", "重新载入选项")}
              </button>
            </p>
          )}
        </>
      )}
      <details>
        <summary>{t("Change search or market", "调整关键词或市场")}</summary>
        <form className="commerce-draft-form" onSubmit={refine}>
          <fieldset>
            <div className="commerce-draft-fields">
              <label>
                {t("Product keywords", "商品关键词")}
                <input
                  maxLength={150}
                  required
                  value={keywords}
                  onChange={(e) => setKeywords(e.target.value)}
                />
              </label>
              <label>
                {t("Delivery market", "配送市场")}
                <select
                  value={market}
                  onChange={(e) => {
                    setMarket(e.target.value);
                    setLimit("");
                    setTotalLimit("");
                  }}
                >
                  {markets.map(([code, cc, zh]) => (
                    <option key={code} value={code}>
                      {t(code, zh)} · {cc}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t("Maximum unit price", "单件最高价")} · {chosenCurrency}
                <input
                  type="number"
                  min={1 / 10 ** priceDigits(chosenCurrency)}
                  step={1 / 10 ** priceDigits(chosenCurrency)}
                  required={handle.query.max_unit_minor != null}
                  value={limit}
                  onChange={(e) => setLimit(e.target.value)}
                />
              </label>
              <label>
                {t("Order budget", "整单预算")} · {chosenCurrency}
                <input type="number" min={1 / 10 ** priceDigits(chosenCurrency)}
                  step={1 / 10 ** priceDigits(chosenCurrency)} value={totalLimit}
                  required={handle.query.max_total_minor != null}
                  onChange={(e) => setTotalLimit(e.target.value)} />
              </label>
            </div>
            <button type="submit" className="secondary">
              {t("Search real shops", "查询真实商品")}
            </button>
          </fieldset>
        </form>
      </details>
    </section>
  );
}
