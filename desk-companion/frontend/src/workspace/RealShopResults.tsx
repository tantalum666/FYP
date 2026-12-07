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
  options?: Partial<Record<"color" | "size", string>>;
  rating?: { value: number; count: number };
};
type Catalog = CatalogHandle & {
  offers: Offer[];
  guest_draft?: { number: number; quantity: number };
};
type CheckedOffer = Offer & {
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
          if (active && !controller.signal.aborted && Date.now() < expires)
            setCatalog(value);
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
      if (!controller.signal.aborted && Date.now() < expires) setDetail(value);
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
    if (keywords.trim())
      onSearch({
        query: keywords.trim(),
        country: market,
        currency,
        ...(handle.query.quantity == null ? {} : { quantity: handle.query.quantity }),
        ...(keywords.trim() === handle.query.query && handle.query.color ? { color: handle.query.color } : {}),
        ...(keywords.trim() === handle.query.query && handle.query.size ? { size: handle.query.size } : {}),
        ...(ceiling == null ? {} : { max_unit_minor: ceiling }),
      });
  }
  return (
    <section
      className="commerce-order real-shop-results"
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
              <ul className="real-product-list">
                {catalog.offers.map((offer) => (
                  <li key={offer.number}>
                    <button
                      type="button"
                      className="real-product-choice"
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
                        <b>{offer.title}</b>
                        <small>{offer.seller}</small>
                        {(offer.options?.color || offer.options?.size) && (
                          <small>{[offer.options.color, offer.options.size].filter(Boolean).join(" · ")}</small>
                        )}
                        {offer.rating && (
                          <small>{offer.rating.value}/5 · {t(`${offer.rating.count} ratings`, `${offer.rating.count} 条评分`)}</small>
                        )}
                      </span>
                      <strong>
                        {amount(offer.amount_minor, offer.currency)}
                      </strong>
                    </button>
                  </li>
                ))}
              </ul>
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
              <strong>{detail.title}</strong>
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
              {!detail.within_unit_budget && (
                <p role="status">
                  {t("Above your unit budget", "已超出单件预算")}
                </p>
              )}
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
                  onChange={(e) => setMarket(e.target.value)}
                >
                  {markets.map(([code, cc, zh]) => (
                    <option key={code} value={code}>
                      {t(code, zh)} · {cc}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t("Maximum unit price", "单件最高价")}
                <input
                  type="number"
                  min={1 / 10 ** priceDigits(chosenCurrency)}
                  step={1 / 10 ** priceDigits(chosenCurrency)}
                  required={handle.query.max_unit_minor != null}
                  value={limit}
                  onChange={(e) => setLimit(e.target.value)}
                />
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
