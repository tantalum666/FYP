import { CatalogueFilters, type CatalogueQuery } from "./CatalogueFilter";
import type { Translate } from "../types";
import {
  hkd,
  reviewRef,
  shopStatus,
  shopTitle,
  type CommerceRef,
  type SandboxShop,
} from "./commercePresentation";
export type { SandboxShop } from "./commercePresentation";

export function SandboxShopCard({
  order,
  t,
  busy,
  onDecision,
  onEditBasket,
  onFilterCatalogue,
  onPriceWatch,
}: {
  order: SandboxShop;
  onPriceWatch?: (id:string)=>void;
  t: Translate;
  busy: boolean;
  onDecision: (text: string, review: CommerceRef) => void;
  onEditBasket?: (review: CommerceRef) => void;
  onFilterCatalogue?: (message:string,review:CommerceRef,query:CatalogueQuery) => void;
}) {
  const { quote: q, receipt: r } = order;
  const choose = (message: string) =>
    onDecision(message, reviewRef(order, "shop"));
  const editButton = onEditBasket && <button type="button" className="secondary" disabled={busy}
    onClick={() => onEditBasket(reviewRef(order,"shop"))}>{t("Edit basket","调整清单")}</button>;
  const findAlternatives = order.can_search_again && (
    <button type="button" disabled={busy} onClick={() => choose(t("Find same-store alternatives", "查找同店替代商品"))}>
      {t("Find same-store alternatives", "查找同店替代商品")}
    </button>
  );
  if (!q) return (
    <section className="assistant-action-card commerce-order" aria-label={t("Test shop order", "测试购物订单")}>
      <strong>{shopStatus(order, t)}</strong>
      {order.state === "choosing" && (
        <>
          {order.catalogue && onFilterCatalogue &&
            <CatalogueFilters key={order.version} t={t} disabled={busy} original={order.catalogue}
              onSearch={(message,query)=>onFilterCatalogue(message,reviewRef(order,"shop"),query)}/>}
          {order.comparison && (order.comparison.limited || order.comparison.eligible > 3) && <p>
            {t(`Checked ${order.comparison.checked} products. Showing ${order.alternatives?.length ?? 0} verified choices by total price.`,
               `已核对 ${order.comparison.checked} 款商品，按整单价格展示 ${order.alternatives?.length ?? 0} 个已核实的选项。`)}
          </p>}
          {order.catalogue?.budget_minor != null && <p>{t("Budget including delivery","含运费预算")} {hkd(order.catalogue.budget_minor)}</p>}
          {order.unavailable_reason && !!order.alternatives?.length && <p role="status">{t("That choice is no longer available.", "刚选的方案已不可用。")}</p>}
          {order.alternatives?.map((option) => (
            <button type="button" className="commerce-choice" disabled={busy} key={option.number}
              onClick={() => choose(option.basket_items || order.catalogue ? t(`Select option ${option.number}`, `选择第${option.number}项`) : t(`Recheck ${option.sku} × ${option.quantity}`, `选 ${option.sku} × ${option.quantity}`))}>
              <strong>{option.number}. {option.basket_items ? t("Review matching items", "核对匹配的商品") : `${option.name} × ${option.quantity}`}</strong>
              {option.basket_items?.map(line => <span key={line.sku}>{line.name} × {line.quantity}</span>)}
              <span>{option.subtotal_minor != null ? `${t("Items","商品")} ${hkd(option.subtotal_minor)} · ` : option.basket_items ? "" : option.sku + " · "}{option.requires_delivery === false ? t("No delivery needed", "无需配送") : `${t("Delivery", "运费")} ${hkd(option.shipping_minor)}`}</span>
              <b>{t("Basket", "整单")} {hkd(option.total_minor)}</b>
            </button>
          ))}
          <button type="button" disabled={busy} onClick={() => choose(t("Cancel", "取消购物"))}>{t("Cancel", "取消")}</button>
        </>
      )}
      {["revising","edit_unavailable"].includes(order.state) && <div className="workspace-inline-actions">
        {editButton}{!order.needs_edit_details && <button type="button" className="secondary" disabled={busy}
          onClick={() => choose(t("Recheck this basket","重新核对这份购物清单"))}>{t("Recheck price","重新核价")}</button>}
      </div>}
      {findAlternatives}
    </section>
  );
  const terms = q.terms,
    total = hkd(terms.total_minor);
  const revised = order.state === "reprice",
    retry = order.state === "retry",
    atCheckout = order.state === "quoted" || revised || retry;
  const receiptAmount = (minor?: number | null) =>
    minor == null ? t("Unverified", "待核实") : hkd(minor);
  const fields = (
    <>
      {"item_names" in q ? (
        <ul>
          {q.terms.items.map((line) => (
            <li key={line.product_id}>
              {q.item_names[line.product_id]} ({line.sku}) × {line.quantity}
              {" · "}{hkd(line.subtotal_minor / line.quantity)} {t("each", "每件")}
              {" · "}{t("Subtotal", "小计")} {hkd(line.subtotal_minor)}
              {line.discount_minor > 0 && <> · {t("Discount", "优惠")} −{hkd(line.discount_minor)}</>}
              {line.tax_minor > 0 && <> · {t("Tax", "税费")} {hkd(line.tax_minor)}</>}
              {line.subtotal_tax_minor !== line.tax_minor && (
                <> · {t("Tax before discount", "优惠前税额")} {hkd(line.subtotal_tax_minor)}</>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <>
          <div>{q.name} × {q.terms.quantity} · {hkd(q.unit_minor)} {t("each", "每件")}</div>
          <div>{q.terms.sku}</div>
        </>
      )}
      {q.shipping_name && <div>{q.shipping_name} · {terms.rate_id}</div>}
      <div>
        {t("Items", "商品")} {hkd(terms.subtotal_minor)} ·{" "}
        {t("Delivery", "运费")} {hkd(terms.shipping_minor)}
      </div>
      {terms.tax_minor > 0 && (
        <div>
          {t("Tax", "税费")} {hkd(terms.tax_minor)}
        </div>
      )}
      {terms.fees_minor > 0 && (
        <div>
          {t("Fees", "附加费")} {hkd(terms.fees_minor)}
        </div>
      )}
      {"item_names" in q && q.terms.fees.map((fee, index) => (
        <div key={index}>
          {fee.name} {hkd(fee.total_minor)}
          {fee.tax_minor > 0 && <> · {t("Tax", "税费")} {hkd(fee.tax_minor)}</>}
        </div>
      ))}
      {"item_names" in q && q.terms.shipping_tax_minor > 0 && (
        <div>{t("Delivery tax", "运费税额")} {hkd(q.terms.shipping_tax_minor)}</div>
      )}
      {terms.discount_minor > 0 && (
        <div>
          {t("Discount", "优惠")} −{hkd(terms.discount_minor)}
        </div>
      )}
      {r && (
        <div>
          {r.last_verified && <div>{t("Last verified amounts", "上次核实的金额")}</div>}
          WooCommerce #{r.order} · Stripe · {t("Test charge", "模拟扣款")}{" "}
          {hkd(r.charged_minor)}
          {("pending_minor" in r || r.refunded_minor != null || r.last_verified) && (
            <>
              {" · "}{t("Settled refund", "已到账退款")} {receiptAmount(r.refunded_minor)}
              {" · "}{t("Net charge", "净扣款")} {receiptAmount(r.net_minor)}
              {" · "}{t("Pending refund", "待到账退款")} {receiptAmount(r.pending_minor)}
            </>
          )}
        </div>
      )}
      {r?.buyer_cancel_requested && (
        <div>{t("Buyer cancellation received", "商户已受理买家撤单")}</div>
      )}
    </>
  );
  return (
    <section
      className="assistant-action-card commerce-order"
      aria-label={t("Test shop order", "测试购物订单")}
    >
      {atCheckout ? (
        <>
          <strong>{shopTitle(q, t)}</strong>
          {order.budget_minor!=null && <p>{t("Whole-order budget","已设整单预算上限")} {hkd(order.budget_minor)}</p>}
          {order.previous_purchase_minor != null && <p>{t("Previous order total", "上次整单价")} {hkd(order.previous_purchase_minor)}</p>}
          {order.cart_adjusted && order.previous && <p>{t("Previous basket total","调整前整单")} {hkd(order.previous.terms.total_minor)}</p>}
          <p>
            {t("Items", "商品")} {hkd(terms.subtotal_minor)} ·{" "}
            {q.destination === "HK"
              ? t("HK delivery", "香港运费")
              : t("Delivery", "运费")}{" "}
            {hkd(terms.shipping_minor)}
            {terms.tax_minor > 0 && (
              <>
                {" "}
                · {t("Tax", "税费")} {hkd(terms.tax_minor)}
              </>
            )}
            {terms.fees_minor > 0 && (
              <>
                {" "}
                · {t("Fees", "附加费")} {hkd(terms.fees_minor)}
              </>
            )}
            {terms.discount_minor > 0 && (
              <>
                {" "}
                · {t("Discount", "优惠")} −{hkd(terms.discount_minor)}
              </>
            )}
          </p>
          {revised && order.previous && (
            <p role="status">
              {order.previous.terms.total_minor === order.review_minor
                ? t(`Details changed · Total still ${total}`, `明细已变 · 总价仍为 ${total}`)
                : <>{t("New total", "总价已变")} · {hkd(order.previous.terms.total_minor)} → {total}</>}
            </p>
          )}
          {retry && <p role="status">{shopStatus(order, t)}</p>}
          <div className="workspace-inline-actions">
            <button
              type="button"
              className="primary"
              disabled={busy}
              onClick={() =>
                choose(
                  retry
                    ? t("Recover shop order", "恢复原购物订单")
                    : revised
                      ? t(`Pay new total ${total}`, `按新总价支付 ${total}`)
                      : t(`Pay ${total}`, `确认支付 ${total}`),
                )
              }
            >
              {retry
                ? t("Recover original order", "恢复原订单")
                : t(`Pay ${total} · test`, `模拟支付 ${total}`)}
            </button>
            {!retry && (
              <button
                type="button"
                className="secondary"
                disabled={busy}
                onClick={() => choose(t("Cancel", "取消购物"))}
              >
                {revised ? t("Decline", "拒绝新价") : t("Cancel", "取消")}
              </button>
            )}
            {!retry && editButton}
            {order.can_watch && onPriceWatch && <button type="button" className="text-button" disabled={busy}
              onClick={()=>onPriceWatch(order.id)}>{t("Watch basket price","整篮到价提醒")}</button>}
          </div>
          <details>
            <summary>{t("Order details", "订单明细")}</summary>
            {fields}
          </details>
        </>
      ) : (
        <details className="commerce-receipt">
          <summary>{shopStatus(order, t)}</summary>
          <div className="commerce-detail-body">
            {fields}
            {findAlternatives}
            {order.state === "refund_review" && (
              <p>
                {t(
                  "The merchant needs to reconcile this refund.",
                  "这笔退款需要商户核查。",
                )}
              </p>
            )}
            {order.state === "completed" &&
              r?.can_cancel &&
              !order.cancel_unavailable && (
                <button
                  type="button"
                  className="secondary"
                  disabled={busy}
                  onClick={() =>
                    choose(
                      t(
                        "Cancel this shopping order and request a full refund",
                        "取消这笔购物订单并全额退款",
                      ),
                    )
                  }
                >
                  {t("Cancel and refund", "撤单并退款")} {hkd(r.charged_minor)}
                </button>
              )}
            {(r || order.state === "unverified") && (
              <button
                type="button"
                className="secondary"
                disabled={busy}
                onClick={() =>
                  choose(
                    t("Check my shopping refund", "查回这笔购物订单的退款结果"),
                  )
                }
              >
                {t("Check original payment", "查原付款")}
              </button>
            )}
          </div>
        </details>
      )}
      {order.state === "refund_retry" && r && !r.last_verified && (
        <button
          type="button"
          disabled={busy}
          onClick={() =>
            choose(
              t(
                "Cancel this shopping order and request a full refund",
                "取消这笔购物订单并全额退款",
              ),
            )
          }
        >
          {t("Retry cancellation", "重试撤单")} {hkd(r.charged_minor)}
        </button>
      )}
    </section>
  );
}
