import { ArrowUpRight, Check, ChevronRight, RefreshCw } from "lucide-react";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import { useSiteReview, type Offer } from "./useSiteReview";
import { MarketplaceOffers } from "./MarketplaceOffers";
import { OwnerCheckout } from "./OwnerCheckout";
import "./site-offers.css";

function OfferLine({
  item,
  quantity,
  t,
}: {
  item: Offer;
  quantity: number;
  t: Translate;
}) {
  const money = (n: number) => formatCurrencyMinor(n, item.currency, t);
  const terms = new Set(item.terms);
  const features = [
    terms.has("roomOnly") && t("Room only", "仅住宿"),
    terms.has("breakfastIncluded") && t("Breakfast included", "含早餐"),
    terms.has("freeCancellation") &&
      t("Free cancellation option", "有免费取消选项"),
    terms.has("payAtProperty") && t("Pay at property", "到店付款"),
  ].filter(Boolean);
  return (
    <>
      <span className="site-option-info">
        <strong>{item.title}</strong>
        <small>
          {[
            item.platform !== "trivago" && item.platform,
            item.seller,
            item.market,
            item.place,
          ]
            .filter(Boolean)
            .join(" · ")}
        </small>
        {features.length > 0 && <small>{features.join(" · ")}</small>}
      </span>
      <span className="site-price">
        <strong>
          {item.total_minor == null
            ? t("Check at seller", "到店核价")
            : money(item.total_minor)}
        </strong>
        {!!item.unit_minor && quantity > 1 && (
          <small>
            {quantity} × {money(item.unit_minor)}
          </small>
        )}
        {!!item.extra_minor && (
          <small>
            {t("Incl. city tax", "含城市税")} {money(item.extra_minor)}
          </small>
        )}
      </span>
    </>
  );
}

export function SiteOffers({
  review,
  t,
  earlier,
  onResearch,
  onContinue,
}: {
  review: { id: string; chat: string };
  t: Translate;
  earlier: boolean;
  onContinue?: (id?: string) => void;
  onResearch?: (label: string) => void;
}) {
  const { view, busy, issue, tooLate, retryAfter, refresh, act, updateBuyer } =
    useSiteReview(review, earlier);
  const problem = issue && (
    <div role="alert" className="site-issue">
      <span>
        {issue === "MARKET_ALREADY_OPEN"
          ? t(
              "This item already has an open checkout. Say “Purchases” to check it first.",
              "这件商品还有一笔未核对记录。请说「购买记录」先核对，避免重复付款。",
            )
          : issue === "SITE_REVIEW_CHANGED"
            ? t(
                "This offer changed. Reload to check the current item and quantity before confirming.",
                "这份报价已更新。请重新读取，核对当前商品或房型和数量后再确认。",
              )
            : issue === "SITE_CHECK_ORIGINAL"
              ? t(
                  "This item has a test order awaiting verification. Check it in Purchases first.",
                  "这件商品还有一笔测试单未核实。请先到「购买记录」核对原单。",
                )
              : issue === "SITE_DEMO_DISABLED"
                ? t(
                    "The test merchant isn't connected or its access expired. No real order was placed.",
                    "测试服务未连接或已过期，没有提交真实订单。",
                  )
                : issue === "SITE_BUSY"
                  ? t(
                      "This site is busy. Try again later.",
                      "商家暂时限制了查询，稍后再试。",
                    )
                  : issue === "SITE_NOT_FOUND" ||
                      issue === "PRIVATE_CONTEXT_HIDDEN"
                    ? t(
                        "Return to the original login to check this offer.",
                        "请回原登录查看这张报价。",
                      )
                    : t(
                        "I couldn't verify the current state. Check the original before proceeding.",
                        "暂时无法核实当前状态，请先查看原记录。",
                      )}
      </span>
      <button
        type="button"
        className="secondary"
        onClick={() =>
          issue === "MARKET_ALREADY_OPEN" && onContinue
            ? onContinue()
            : void refresh()
        }
        disabled={!!busy}
      >
        <RefreshCw size={15} />
        {issue === "MARKET_ALREADY_OPEN" && onContinue
          ? t("Go to purchases", "查看购买记录")
          : t("Reload", "重新读取")}
      </button>
    </div>
  );
  if (!view)
    return (
      problem || <p role="status">{t("Checking offers…", "正在读取报价…")}</p>
    );
  if (view.owner_checkout)
    return (
      <OwnerCheckout
        record={view.owner_checkout}
        t={t}
        update={updateBuyer}
        reload={() => void refresh()}
      />
    );
  const stay = view.kind === "stay";
  const q = view.query;
  const qty = q?.quantity || 1;
  const finished = view.state === "confirmed" && view.receipt;
  const pending = view.state === "checking" || view.state === "unverified";
  const expired =
    view.state === "expired" ||
    (tooLate &&
      (view.state === "review" ||
        view.state === "offers" ||
        view.state === "handoff"));
  const headline = stay
    ? t("Compare stays", "住宿报价")
    : t("Compare products", "商品报价");
  if (!expired && (view.market_test || (view.market && view.offers?.length))) {
    return (
      <>
        <MarketplaceOffers
          view={view}
          onContinue={onContinue}
          t={t}
          act={act}
          busy={busy}
          error={!!issue}
        />
        {problem}
      </>
    );
  }
  const offers = view.offers || [];
  const option = (item: Offer, i: number) => {
    const line = (
      <>
        <span className="site-rank">{i + 1}</span>
        <OfferLine item={item} quantity={qty} t={t} />
      </>
    );
    if (view.demo && view.unit_only)
      return (
        <div className="site-choice site-unit" key={i}>
          {line}
        </div>
      );
    return view.demo ? (
      <button
        type="button"
        className="site-choice"
        key={i}
        onClick={() => void act("review", i + 1)}
        disabled={!!busy || !!retryAfter}
      >
        {line}
        <ChevronRight size={16} />
      </button>
    ) : (
      <a
        className="site-choice"
        aria-current={view.focus === i + 1 ? "true" : undefined}
        key={i}
        href={item.url}
        target="_blank"
        rel="noopener noreferrer"
        referrerPolicy="no-referrer"
      >
        {line}
        <ArrowUpRight size={16} />
      </a>
    );
  };
  return (
    <section
      className="commerce-order site-offers"
      aria-label={headline}
      data-read-start=""
    >
      <div className="site-heading">
        <strong>
          {view.source === "retail" || view.source === "trivago"
            ? headline
            : view.label}
        </strong>
        <span>
          {view.demo
            ? t("Test only", "仅测试")
            : stay
              ? t("via trivago · per stay", "trivago · 全程价")
              : offers.length
                ? t("via OmniCommerce · subtotal", "OmniCommerce · 商品小计")
                : t("Seller site", "原站查询")}
        </span>
      </div>
      {q && (
        <p className="site-summary">
          {stay
            ? [
                q.hotel || q.city,
                q.checkin + " → " + q.checkout,
                t(
                  q.rooms === 1 ? "1 room" : q.rooms + " rooms",
                  q.rooms + " 间房",
                ),
                t(
                  q.adults === 1 ? "1 adult" : q.adults + " adults",
                  q.adults + " 位成人",
                ),
              ]
                .filter(Boolean)
                .join(" · ")
            : [
                q.product,
                ...[q.color, q.size].filter(
                  (value) =>
                    value &&
                    !q.product?.toLowerCase().includes(value.toLowerCase()),
                ),
                view.unit_only
                  ? t("Unit price · quantity not set", "单件价 · 数量待定")
                  : "× " + qty,
              ]
                .filter(Boolean)
                .join(" · ")}
        </p>
      )}
      {expired ? (
        <p>
          {view.issue === "replaced"
            ? t(
                "Your request changed. This earlier quote is closed.",
                "要求已更新，这份旧报价已关闭。",
              )
            : t(
                "This quote expired. Ask for a fresh search.",
                "报价已过期，请重新查询。",
              )}
        </p>
      ) : view.state === "declined" ? (
        <p>{t("Closed without submitting.", "已关闭，没有提交。")}</p>
      ) : (
        <>
          {view.issue === "busy" && (
            <p role="status">
              {retryAfter
                ? t(
                    "The hotel is busy. Try again after ",
                    "酒店暂时限制查询，请稍后重试。可重试时间 ",
                  ) + retryAfter
                : t(
                    "The hotel limited requests. You can try again.",
                    "酒店刚才限制了查询。现在可以重试。",
                  )}
            </p>
          )}
          {view.state === "offers" &&
            view.issue === "busy" &&
            !offers.length && (
              <button
                type="button"
                className="secondary"
                disabled={!!busy || !!retryAfter}
                onClick={() => void act("refresh")}
              >
                <RefreshCw size={15} />
                {t("Check these dates again", "按原条件重新查房")}
              </button>
            )}
          {view.issue === "no_result" && (
            <p>
              {t(
                "No matching rooms. Try other dates.",
                "没有找到符合条件的房间，试试别的日期。",
              )}
            </p>
          )}
          {view.state === "offers" && !!offers.length && (
            <>
              {view.comparison && (
                <p className="site-comparison">
                  {t(view.comparison.en, view.comparison.zh)}
                </p>
              )}
              {view.demo && view.unit_only && (
                <p>
                  {t(
                    "Tell me the quantity to review the total.",
                    "告诉我数量，再选款核价。",
                  )}
                </p>
              )}
              <div className="site-list">{offers.slice(0, 3).map(option)}</div>
              {offers.length > 3 && (
                <details open={(view.focus ?? 0) > 3 || undefined}>
                  <summary>
                    {t("More offers", "更多报价")} · {offers.length - 3}
                  </summary>
                  <div className="site-list">
                    {offers.slice(3).map((v, i) => option(v, i + 3))}
                  </div>
                </details>
              )}
            </>
          )}
          {!view.demo && (
            <>
              <p className="site-disclosure">
                {!offers.length
                  ? t(
                      "No verified price. Check your search at the original site.",
                      "没有核实到价格，请到原站核对搜索条件。",
                    )
                  : stay
                    ? t(
                        "Opens the offer on trivago. Confirm availability, fees and cancellation terms at checkout. Nothing booked.",
                        "通过 trivago 打开报价，房态、税费和取消条款以预订网站为准。尚未预订。",
                      )
                    : t(
                        "Catalogue prices only. Check the variant, stock, delivery region, shipping and taxes with the seller. Nothing ordered.",
                        "仅供比价。请在原店核对款式、库存、配送地区、运费和税费。尚未下单。",
                      )}
              </p>
              {view.search_url && (
                <div className="site-actions">
                  <a
                    className="secondary site-visit"
                    href={view.search_url}
                    referrerPolicy="no-referrer"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {t(`Search on ${view.label}`, `在${view.label}查找`)}{" "}
                    <ArrowUpRight size={15} />
                  </a>
                  {view.state === "handoff" && onResearch && (
                    <button
                      type="button"
                      className="text-button"
                      onClick={() => onResearch(view.label)}
                    >
                      {t("Review cloud lookup", "让 Alice 核对网页")}
                    </button>
                  )}
                </div>
              )}
            </>
          )}
          {view.selected && (
            <div className="site-selection">
              <OfferLine item={view.selected} quantity={qty} t={t} />
            </div>
          )}
          {view.state === "review" && view.demo && view.selected && (
            <>
              {view.changed && (
                <p role="alert">
                  {t(
                    "The price changed. Check the new amount before confirming.",
                    "报价已变，请按新金额重新核对。",
                  )}
                </p>
              )}
              <p>
                {stay
                  ? t(
                      "One simulated reservation, no real stay or charge. No email will be sent.",
                      "使用虚构住客提交演示预订，不入住、不扣款、不发邮件。",
                    )
                  : t(
                      "WooCommerce test gateway. No shipment or real charge.",
                      "WooCommerce 模拟支付，不发货、不扣款。",
                    )}
              </p>
              <div className="site-actions">
                <button
                  type="button"
                  className="primary"
                  onClick={() => void act("confirm")}
                  disabled={!!busy || !!issue || !!retryAfter}
                >
                  {stay
                    ? t("Confirm demo reservation", "确认测试预订")
                    : t("Confirm test purchase", "确认测试购买")}{" "}
                  ·{" "}
                  {formatCurrencyMinor(
                    view.selected.total_minor ?? 0,
                    view.selected.currency,
                    t,
                  )}
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => void act("decline")}
                  disabled={!!busy}
                >
                  {t("Cancel", "取消")}
                </button>
              </div>
            </>
          )}
          {pending && (
            <p role="status">
              {t(
                "The result is not verified. Check the original record only.",
                "结果待核实，请只查询原单，不要重新提交。",
              )}
            </p>
          )}
          {finished && (
            <div className="site-result" role="status">
              <Check size={17} />
              <span>
                {finished.paid
                  ? t("Test payment verified", "测试支付已核实")
                  : t(
                      "Demo reservation confirmed · unpaid",
                      "演示预订已确认 · 未付款",
                    )}
                {" · "}
                {t("Reference", "编号")} {finished.number}
              </span>
            </div>
          )}
          {(pending || finished) && (
            <button
              type="button"
              className="secondary"
              disabled={!!busy || !!retryAfter}
              onClick={() => void act("check")}
            >
              {t("Check original record", "核对原单")}
            </button>
          )}
        </>
      )}
      {busy && (
        <p role="status">
          {busy === "review"
            ? t("Rechecking price…", "正在重新核价…")
            : busy === "confirm"
              ? t("Submitting once…", "正在提交，请勿重复操作…")
              : t("Checking…", "正在核实…")}
        </p>
      )}
      {problem}
    </section>
  );
}
