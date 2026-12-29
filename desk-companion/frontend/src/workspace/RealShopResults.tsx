import { useEffect, useRef, useState } from "react";
import { request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import { ShopGuestCheckout } from "./ShopGuestCheckout";
import { ShopifyTestCheckout } from "./ShopifyTestCheckout";

export type RealShopQuery = {
  query: string;
  country: string;
  currency: string;
  max_unit_minor?: number;
  max_total_minor?: number;
  quantity?: number;
  color?: string;
  size?: string;
  skip_defaults?: boolean;
  test_checkout?: boolean;
};
export type CatalogHandle = {
  token: string;
  replaces?: string;
  query: RealShopQuery;
  observed_at: string;
  expires: string;
  start_at?: number;
  show_test?: boolean;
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
  pattern_unverified?: boolean;
  within_budget?: boolean;
  options?: Partial<Record<"color" | "size" | "capacity", string>>;
  rating?: { value: number; count: number };
};
type Catalog = CatalogHandle & {
  offers: Offer[];
  test_store_connected?: boolean;
  page: number;
  scanned: number;
  has_more: boolean;
  limited: boolean;
  guest_draft?: { number: number; quantity: number };
  checked_offer?: CheckedOffer;
  comparison?: {
    priced: number;
    rated: number;
    lowest_price?: number[];
    most_reviewed?: number[];
    value_pick?: { number: number; compared: number };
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
  test_checkout_available?: boolean;
  test_order?: string;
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

function CheckedProduct({ offer, quantity, t }: { offer: CheckedOffer; quantity: number; t: Translate }) {
  const { title, variant, seller, options, rating } = offer;
  const details = [
    options?.color && t(`Color ${options.color}`, `颜色 ${options.color}`),
    options?.size && t(`Size ${options.size}`, `尺码 ${options.size}`),
    options?.capacity && t(`Capacity ${options.capacity}`, `容量 ${options.capacity}`),
    t(`Quantity ${quantity}`, `数量 ${quantity}`),
  ];
  return (
    <div className="checked-product">
      <strong>{offer.number}. {title}</strong>
      <span>{seller}{variant !== title && ` · ${variant}`}</span>
      <span className="checked-options">{details.filter(Boolean).join(" · ")}</span>
      {rating && <small>{rating.value}/5 · {t(rating.count === 1 ? "1 rating" : `${rating.count} ratings`, `${rating.count} 条评分`)}</small>}
    </div>
  );
}

export function RealShopResults({
  handle,
  chat,
  t,
  onSearch,
  onAlert,
}: {
  handle: CatalogHandle;
  chat: string;
  t: Translate;
  onSearch: (query: RealShopQuery) => void;
  onAlert?: () => void;
}) {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [detail, setDetail] = useState<CheckedOffer | null>(null);
  const [expired, setExpired] = useState(false);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState<number | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [offset, setOffset] = useState(Math.max(0, (handle.start_at ?? 1) - 1));
  const [pageError, setPageError] = useState(false);
  const total = catalog?.offers.length ?? 0;
  const start = offset < total ? offset : 0;
  const end = Math.min(total, start + 3);
  const quantity = handle.query.quantity ?? 1;
  const [requestedTest, setRequestedTest] = useState(false);
  const testOnly = !!(requestedTest || handle.show_test || handle.query.test_checkout);
  const tradeoff = catalog?.comparison?.tradeoff;
  const pick = catalog?.comparison?.value_pick;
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
      setPageError(false);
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
            if (value.query.test_checkout) setRequestedTest(true);
            if (value.checked_offer) {
              const selected = value.checked_offer.number - 1;
              setOffset(current => selected >= current && selected < current + 3 ? current : selected);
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
  async function more() {
    if (!catalog?.has_more || busy !== null || expired || Date.now() >= expires) return;
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setBusy(0);
    setPageError(false);
    try {
      const next = await request<Catalog>(root + "/more" + query + "&after_page=" + catalog.page,
        { method: "POST", signal: controller.signal });
      if (controller.signal.aborted || Date.now() >= expires) return;
      setCatalog(next);
      if (next.query.test_checkout) setRequestedTest(true);
      if (next.offers.length > total) showOffers(total);
    } catch (reason) {
      if (controller.signal.aborted) return;
      if ((reason as { status?: number })?.status === 410) {
        setExpired(true);
        setCatalog(null);
        setDetail(null);
      } else setPageError(true);
    } finally {
      if (!controller.signal.aborted) setBusy(null);
    }
  }
  function showOffers(position: number) {
    setOffset(position);
    setDetail(null);
    setError(false);
    setPageError(false);
  }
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
    setPageError(false);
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
        ...(testOnly ? { test_checkout: true } : {}),
        ...(keywords.trim() === handle.query.query && handle.query.skip_defaults ? { skip_defaults: true } : {}),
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
          {testOnly && (catalog?.test_store_connected === false
            ? t(" · Price check only", " · 仅演练查价")
            : t(" · Test checkout only", " · 仅测试付款"))}
        </span>
        {onAlert && catalog && !expired && !error && handle.query.currency === "HKD" && (
          <button type="button" className="text-button" onClick={onAlert}>
            {t("Watch this search", "按条件盯价")}
          </button>
        )}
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
            onClick={() => onSearch(testOnly ? { ...handle.query, test_checkout: true } : handle.query)}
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
              {pick && !detail ? <details className="catalogue-price-note">
                <summary>{t(`Why option ${pick.number}?`, `为什么推荐第 ${pick.number} 款？`)}</summary>
                <p>{t(
                  `Of ${pick.compared} rated items in ${handle.query.currency}, this is the cheapest with at least the median rating and review count and a price at or below the median.`,
                  `在 ${pick.compared} 款有评分的 ${handle.query.currency} 商品中，先选出价格不高于中位数、评分和评价数都不低于中位数的款式，再选其中最便宜的。`,
                )}</p>
              </details> : tradeoff && !detail && <p className="catalogue-price-note">
                {t(
                  `For ${tradeoff.quantity}, option ${tradeoff.cheapest} saves ${amount(tradeoff.difference_minor,tradeoff.currency)} before delivery and tax. It has ${tradeoff.cheapest_count} rating(s) compared with ${tradeoff.alternative_count} for option ${tradeoff.alternative}.`,
                  `按 ${tradeoff.quantity} 件算，第 ${tradeoff.cheapest} 款比第 ${tradeoff.alternative} 款省 ${amount(tradeoff.difference_minor,tradeoff.currency)}，运费和税费另计。两款分别有 ${tradeoff.cheapest_count} 条和 ${tradeoff.alternative_count} 条评分。`,
                )}
              </p>}
              <ul className="real-product-list">
                {catalog.offers.slice(start, end).map((offer) => (
                  <li key={offer.number}>
                    <button
                      type="button"
                      className="real-product-choice"
                      data-suggested={pick?.number === offer.number || undefined}
                      aria-pressed={detail?.number === offer.number}
                      disabled={busy !== null}
                      onClick={() => void inspect(offer.number)}
                    >
                      {offer.image && (
                        <img
                          key={offer.image}
                          alt=""
                          crossOrigin="anonymous"
                          referrerPolicy="no-referrer"
                          decoding="async"
                          loading="lazy"
                          src={offer.image}
                          onError={(e) => {
                            e.currentTarget.hidden = true;
                          }}
                        />
                      )}
                      <span>
                        <b>{offer.number}. {offer.title}</b>
                        <small>{[offer.seller, offer.options?.color, offer.options?.size, offer.options?.capacity].filter(Boolean).join(" · ")}</small>
                        {offer.available !== true && <small>{offer.available === false
                          ? t("Out of stock", "已缺货") : t("Stock not verified", "库存待核对")}</small>}
                        {offer.within_budget === false && <small>{t("Over budget", "超出预算")}</small>}
                        {offer.rating && (
                          <small>{offer.rating.value}/5 · {t(offer.rating.count === 1 ? "1 rating" : `${offer.rating.count} ratings`, `${offer.rating.count} 条评分`)}</small>
                        )}
                        {catalog.comparison && catalog.comparison.rated > 1 &&
                          catalog.comparison.most_reviewed?.length === 1 && catalog.comparison.most_reviewed[0] === offer.number &&
                          <small className="comparison-note">{t("Most ratings", "评价数最多")}</small>}
                      </span>
                      <strong>
                        {amount(offer.amount_minor, offer.currency)}
                        {pick?.number === offer.number &&
                          <small className="comparison-note">{t("Value pick", "综合推荐")}</small>}
                        {quantity > 1 && <small>{t("Subtotal", "小计")} {amount(offer.amount_minor * quantity, offer.currency)}</small>}
                        {catalog.comparison && catalog.comparison.priced > 1 &&
                          catalog.comparison.lowest_price?.length === 1 && catalog.comparison.lowest_price[0] === offer.number &&
                          <small className="comparison-note">{t(`Lowest in ${offer.currency}`, `${offer.currency} 商品价最低`)}</small>}
                      </strong>
                    </button>
                  </li>
                ))}
              </ul>
              {(total > 3 || catalog.has_more) && (
                <nav className="catalog-pages" aria-label={t("Browse matches", "浏览匹配商品")}>
                  {total > 3 && <>
                    <button type="button" className="text-button" disabled={!start || busy !== null}
                      onClick={() => showOffers(Math.max(0, start - 3))}>{t("Previous", "上一页")}</button>
                    <span aria-live="polite">{start + 1}–{end} / {total}</span>
                    <button type="button" className="text-button" disabled={end >= total || busy !== null}
                      onClick={() => showOffers(end)}>{t("Next", "下一页")}</button>
                  </>}
                  {catalog.has_more && <button type="button" className="text-button" disabled={busy !== null}
                    onClick={() => void more()}>{t("Find more on Shopify", "继续查 Shopify")}</button>}
                </nav>
              )}
              {pageError && <p role="alert">{t("Couldn't load more. Your earlier offers are still available.",
                "没能读取下一批，已有的商品仍可查看。")}</p>}
              {catalog.limited && <p>{t("Narrow your search to see other matches.", "请缩小搜索范围以查看其他匹配项。")}</p>}
              {!catalog.offers.length && (
                <p>
                  {t(
                    "This search did not verify an available match.",
                    "本次查询未核实到符合条件的在售款式。",
                  )}
                </p>
              )}
              {!!catalog.offers.length && !detail && (
                <p className="catalogue-price-note">
                  {t(
                    "Select an item to verify its variant and seller. Unit prices exclude any unverified shipping or taxes.",
                    "选一款核对商家和款式。这里列的是单件商品价，运费及适用税费以商家结账为准。",
                  )}
                </p>
              )}
            </>
          )}
          {busy === 0 && <p role="status">{t("Checking more Shopify products…", "正在查下一批 Shopify 商品…")}</p>}
          {busy !== null && busy > 0 && (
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
              data-read-start=""
              aria-label={t("Verified merchant variant", "已核验的商家款式")}
            >
              <CheckedProduct offer={detail} quantity={quantity} t={t} />
              {detail.pattern_unverified && <small className="catalogue-price-note">{t(
                "The seller confirms the color. Check the product photos for prints and logos.",
                "颜色已按商家规格核对。有无印花或标志，请再看商品图。",
              )}</small>}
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
                {detail.checkout_url && !testOnly && (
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
              {detail.test_checkout_available && (
                <ShopifyTestCheckout key={"test/" + detail.number + "/" + detail.checked_at}
                  path={root + "/choices/" + detail.number + "/test-checkout" + query}
                  quantity={quantity} currency={detail.currency} unit={detail.amount_minor}
                  checkedAt={detail.checked_at} existing={!!detail.test_order}
                  showTest={testOnly} onStart={() => setRequestedTest(true)}
                  recheck={() => void inspect(detail.number)} t={t} />
              )}
              {!testOnly && (detail.guest_checkout_available ||
                detail.existing_quantity) && (
                <ShopGuestCheckout
                  key={"merchant/" + detail.number + "/" + detail.checked_at}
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
          {!testOnly && !detail && busy === null && returning && catalog?.guest_draft && (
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
