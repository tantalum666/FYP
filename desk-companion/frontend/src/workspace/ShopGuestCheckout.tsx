import {
  lazy,
  Suspense,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";

const Markdown = lazy(() => import("markdown-to-jsx"));

type Disclosure = {
  type: string;
  code: string;
  content: string;
  field?: string | null;
  disclosure: boolean;
  markdown: boolean;
};
type SellerCheckout = {
  status: string;
  order_confirmed: boolean;
  title: string;
  seller: string;
  quantity: number;
  currency: string;
  unit_minor: number;
  continue_url: string | null;
  totals: { type: string; label: string; amount_minor: number }[];
  messages: Disclosure[];
  links: { label: string; url: string }[];
};

function SourceLink({
  href,
  children,
}: {
  href?: string;
  children?: ReactNode;
}) {
  try {
    const link = new URL(href ?? "");
    if (link.protocol === "https:" && !link.username && !link.password) {
      return (
        <a href={href} target="_blank" rel="noopener noreferrer">
          {children}
        </a>
      );
    }
  } catch {
    /* A non-web destination remains readable as text. */
  }
  return <span>{children}</span>;
}
const markdownOptions = {
  disableParsingRawHTML: true,
  overrides: {
    a: SourceLink,
    img: ({ alt }: { alt?: string }) => <span>{alt}</span>,
  },
};
function stateText(checkout: SellerCheckout, t: Translate) {
  if (checkout.order_confirmed)
    return t("The merchant confirmed an order.", "商家已确认订单。");
  switch (checkout.status) {
    case "completed":
      return t(
        "The merchant has not returned an identifiable order yet.",
        "商家还没有返回可核实的订单。",
      );
    case "canceled":
      return t("The merchant closed this checkout.", "商家已关闭这张结账单。");
    case "complete_in_progress":
      return t(
        "The merchant is processing this checkout.",
        "商家正在处理这张结账单。",
      );
    case "ready_for_complete":
      return t(
        "Ready for your review on the merchant’s site.",
        "可以到商家页面核对并付款。",
      );
    default:
      return t(
        "The merchant needs more details before the final price is known.",
        "商家还需要补充资料才能确定最终应付金额。",
      );
  }
}

export function ShopGuestCheckout({
  path,
  query,
  unit,
  currency,
  expires,
  existingQuantity,
  requestedQuantity,
  budget,
  budgetCurrency,
  t,
  recheck,
}: {
  path: string;
  query: string;
  unit: number;
  currency: string;
  expires: number;
  existingQuantity?: number | null;
  requestedQuantity?: number;
  budget?: number;
  budgetCurrency?: string;
  t: Translate;
  recheck: () => void;
}) {
  const [quantity, setQuantity] = useState(String(existingQuantity ?? requestedQuantity ?? 1));
  const overBudget = budget != null && budgetCurrency === currency && unit * Number(quantity) > budget;
  const [busy, setBusy] = useState(!!existingQuantity);
  const [checkout, setCheckout] = useState<SellerCheckout | null>(null);
  const [error, setError] = useState("");
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);
  useEffect(() => {
    if (!existingQuantity || Date.now() >= expires) return;
    const controller = new AbortController();
    pending.current = controller;
    let timer: ReturnType<typeof setTimeout>;
    const started = Date.now();
    async function resume() {
      try {
        const result = await request<SellerCheckout>(
          path + query + "&quantity=" + existingQuantity,
          { signal: controller.signal },
        );
        if (!controller.signal.aborted && Date.now() < expires)
          setCheckout(result);
      } catch (e) {
        if (controller.signal.aborted) return;
        const code = (e as { code?: string }).code;
        if (
          code === "SHOP_CHECKOUT_BUSY" &&
          Date.now() - started < 20000 &&
          Date.now() < expires
        ) {
          timer = setTimeout(() => void resume(), 750);
          return;
        }
        setError(code ?? "unavailable");
      }
      if (!controller.signal.aborted) {
        setBusy(false);
        pending.current = null;
      }
    }
    void resume();
    return () => {
      controller.abort();
      clearTimeout(timer);
      if (pending.current === controller) pending.current = null;
    };
  }, [path, query, expires, existingQuantity]);
  async function lookup() {
    const qty = Number(quantity);
    if (
      pending.current ||
      Date.now() >= expires ||
      !Number.isInteger(qty) ||
      qty < 1 ||
      qty > 20
    )
      return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setError("");
    try {
      const response = checkout
        ? await request<SellerCheckout>(path + query + "&quantity=" + qty, {
            signal: controller.signal,
          })
        : await request<SellerCheckout>(path + query, {
            method: "POST",
            body: JSON.stringify({ quantity: qty, unit_minor: unit, currency }),
            signal: controller.signal,
          });
      if (!controller.signal.aborted && Date.now() < expires)
        setCheckout(response);
    } catch (e) {
      if (!controller.signal.aborted) {
        setCheckout(null);
        setError((e as { code?: string }).code ?? "unavailable");
      }
    } finally {
      if (!controller.signal.aborted) {
        setBusy(false);
        pending.current = null;
      }
    }
  }
  return (
    <section
      className="shop-guest-checkout"
      aria-label={t("Merchant checkout", "商家结账明细")}
    >
      {checkout ? (
        <>
          <h4>{t("Merchant checkout", "商家结账明细")}</h4>
          <p>
            {checkout.seller} · {checkout.title} × {checkout.quantity}
          </p>
          {checkout.currency !== currency && (
            <p role="status">
              {t("The merchant quotes this checkout in", "商家结账币种为")}{" "}
              {checkout.currency}。
            </p>
          )}
          {checkout.currency === currency && checkout.unit_minor !== unit && (
            <p role="status">
              {t("Current merchant unit price", "商家当前单件价")}{" "}
              {formatCurrencyMinor(checkout.unit_minor, checkout.currency, t)}
            </p>
          )}
          <dl>
            {checkout.totals.map((v, i) => (
              <div key={i}>
                <dt>{v.type === "total" && ["incomplete", "requires_escalation"].includes(checkout.status)
                  ? t("Provisional total", "暂计金额") : v.label}</dt>
                <dd>
                  {formatCurrencyMinor(v.amount_minor, checkout.currency, t)}
                </dd>
              </div>
            ))}
          </dl>
          {budget != null && (checkout.currency !== budgetCurrency
            ? <p role="status">{t("The checkout currency differs from your budget.", "结账币种与预算不同，请先核对换算金额。")}</p>
            : checkout.totals.some(v => v.type === "total" && v.amount_minor > budget) &&
              <p role="alert">{t("The merchant’s total exceeds your order budget.", "商家返回的金额已超过整单预算。")}</p>)}
          <p role="status">{stateText(checkout, t)}</p>
          {checkout.messages.map((m, i) => (
            <div className="shop-guest-message" key={i}>
              {m.field && <small>{m.field}</small>}
              {m.markdown ? (
                <Suspense fallback={<p>{m.content}</p>}>
                  <Markdown options={markdownOptions}>{m.content}</Markdown>
                </Suspense>
              ) : (
                <p>{m.content}</p>
              )}
            </div>
          ))}
          {checkout.links.length > 0 && (
            <div className="shop-guest-links">
              {checkout.links.map((link, i) => (
                <SourceLink key={i} href={link.url}>
                  {link.label}
                </SourceLink>
              ))}
            </div>
          )}
          <div className="classroom-search-actions">
            {checkout.continue_url && (
              <a
                href={checkout.continue_url}
                className="secondary"
                target="_blank"
                rel="noopener noreferrer"
              >
                {t("Continue at this merchant", "到这家商店继续")}
              </a>
            )}
            <button
              type="button"
              className="text-button"
              disabled={busy}
              onClick={() => void lookup()}
            >
              {t("Check this checkout again", "查回这张结账单")}
            </button>
          </div>
        </>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void lookup();
          }}
        >
          <label>
            {t("Quantity", "数量")}{" "}
            <input
              type="number"
              min={1}
              max={20}
              step={1}
              required
              value={quantity}
              disabled={busy}
              onChange={(e) => setQuantity(e.target.value)}
            />
          </label>
          <button
            className="secondary"
            type="submit"
            disabled={busy || overBudget || error === "SHOPIFY_OPTION_CHANGED"}
          >
            {t("Get merchant checkout details", "向商家索取结账明细")}
          </button>
          {overBudget && <small role="alert">{t("Reduce the quantity to stay within budget.", "当前数量已超出整单预算，可调整数量。")}</small>}
          <small>
            {t(
              "Opens an unpaid guest checkout with this seller using the quantity and delivery country.",
              "用所选数量和配送国家或地区向商家开一张待付款的访客结账单。",
            )}
          </small>
        </form>
      )}
      {busy && (
        <p role="status">
          {t("Checking with the merchant…", "正在向商家核对…")}
        </p>
      )}
      {error && (
        <p role="alert">
          {error === "SHOPIFY_OPTION_CHANGED"
            ? t(
                "The selected offer changed. Recheck the variant and price.",
                "所选款式或价格已变，请重新核对。",
              )
            : error === "SHOP_CHECKOUT_ITEMS_CHANGED"
              ? t(
                  "The merchant checkout items differ from your selection.",
                  "商家结账单中的商品与所选内容有出入。",
                )
              : t(
                  "The merchant checkout could not be verified. You can retry the same request.",
                  "暂未核实商家结账单，可重试原请求。",
                )}
          {error === "SHOPIFY_OPTION_CHANGED" && (
            <button type="button" className="text-button" onClick={recheck}>
              {t("Recheck variant", "重新核对款式")}
            </button>
          )}
        </p>
      )}
    </section>
  );
}
